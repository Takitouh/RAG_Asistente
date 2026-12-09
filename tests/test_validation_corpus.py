import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from normativa.corpus.db import init_db
from scripts.validation_corpus import validation_corpus


def test_private_snapshot(tmp_path):
    source = tmp_path / "source.sqlite"
    init_db(source)
    with sqlite3.connect(source) as conn:
        conn.execute("CREATE TABLE sessions(secret TEXT)")
        conn.execute("INSERT INTO sessions VALUES ('synthetic')")
        conn.execute("INSERT INTO traces(id, created_at, version_id, query, response) VALUES ('t','now','v','synthetic','synthetic')")
    original = source.read_bytes()
    with validation_corpus(source) as first, validation_corpus(source) as second:
        assert first.parent != second.parent
        assert first.parent.stat().st_mode & 0o777 == 0o700
        assert first.stat().st_mode & 0o777 == 0o600
        with closing(sqlite3.connect(first)) as conn:
            assert conn.execute("SELECT count(*) FROM traces").fetchone() == (0,)
            assert not conn.execute("SELECT name FROM sqlite_master WHERE name='sessions'").fetchall()
            assert conn.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            assert not conn.execute("PRAGMA foreign_key_check").fetchall()
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("INSERT INTO traces(id, created_at, version_id, query, response) VALUES ('b','now','v','test','test')")
            conn.commit()
            assert Path(str(first) + "-wal").stat().st_mode & 0o777 == 0o600
    assert not first.parent.exists() and not second.parent.exists()
    assert source.read_bytes() == original


def test_snapshot_cleanup_on_preparation_failure(tmp_path, monkeypatch):
    import scripts.validation_corpus as snapshots
    created = []

    def fail(target):
        created.append(target.parent)
        raise RuntimeError("init failed")

    monkeypatch.setattr(snapshots, "init_db", fail)
    with pytest.raises(RuntimeError, match="init failed"), validation_corpus(tmp_path / "unused"):
        pytest.fail("snapshot must not be yielded")
    assert created and not created[0].exists()

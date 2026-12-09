"""Private, temporary SQLite snapshot containing only documentary data."""
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from normativa.corpus.db import get_connection, init_db

CORPUS_TABLES = ("categories", "families", "documents", "versions", "chunks")


@contextmanager
def validation_corpus(source: Path):
    with TemporaryDirectory(prefix="normativa-validacion-") as directory:
        target = Path(directory) / "corpus.sqlite"
        target.touch(mode=0o600, exist_ok=False)
        init_db(target)
        with (
            closing(get_connection(target)) as connection,
            connection,
        ):
            connection.execute("ATTACH DATABASE ? AS source", (source.resolve(strict=True).as_uri() + "?mode=ro",))
            connection.execute("BEGIN")
            connection.execute("PRAGMA defer_foreign_keys = ON")
            for table in reversed(CORPUS_TABLES):
                connection.execute(f"DELETE FROM main.{table}")
            for table in CORPUS_TABLES:
                source_columns = {row[1] for row in connection.execute(f"PRAGMA source.table_info({table})")}
                columns = ", ".join(
                    '"' + row[1].replace('"', '""') + '"'
                    for row in connection.execute(f"PRAGMA main.table_info({table})")
                    if row[1] in source_columns
                )
                connection.execute(f"INSERT INTO main.{table} ({columns}) SELECT {columns} FROM source.{table}")
        yield target

"""Audita perfiles y aplica únicamente correcciones respaldadas por el corpus."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from normativa.config import settings
from normativa.corpus.source_type import source_type
from normativa.generation.rag_service import authorized_versions
from scripts.diagnosticar_rag import save_report

PROFILE_TYPES = {
    "reglamento_estructurado": "reglamento",
    "procedimiento_institucional": "procedimiento",
    "formato_institucional": "formato",
    "documento_general": "documento_general",
}


def audit(conn: sqlite3.Connection) -> list[dict]:
    conn.row_factory = sqlite3.Row
    versions = conn.execute("""
        SELECT v.id, v.is_active, v.family_id, v.perfil_procesamiento AS perfil_version,
               v.report_json, f.codigo, f.categoria_id, f.perfil_procesamiento AS perfil_familia
          FROM versions v LEFT JOIN families f ON f.id=v.family_id
         ORDER BY v.id
    """).fetchall()
    result = []
    for row in versions:
        item = dict(row)
        processing = json.loads(item.pop("report_json") or "{}")
        recorded = processing.get("profile_used")
        expected_type = PROFILE_TYPES.get(item["perfil_familia"])
        groups = [dict(r) for r in conn.execute("""
            SELECT articulo_tipo, categoria_id, family_id, count(*) AS cantidad
              FROM chunks WHERE version_id=? GROUP BY 1,2,3 ORDER BY 1,2,3
        """, (item["id"],))]
        consistent = bool(groups) and all(
            g["categoria_id"] == item["categoria_id"] and g["family_id"] == item["family_id"]
            and g["articulo_tipo"] != "" and source_type(g["articulo_tipo"]) == expected_type
            for g in groups
        )
        if item["perfil_version"] == item["perfil_familia"]:
            decision = "coincide"
        elif item["is_active"] and recorded == item["perfil_familia"] and expected_type and consistent:
            decision = "corregir"
        else:
            decision = "revision_manual"
        result.append({**item, "perfil_ejecutado":recorded, "fragmentos":groups, "decision":decision})
    return result


def normalized_database(conn: sqlite3.Connection) -> str:
    digest = hashlib.sha256()
    names = conn.execute("""
        SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name
    """).fetchall()
    for (name,) in names:
        table = '"' + name.replace('"','""') + '"'
        cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})")
                if (name,r[1]) != ("versions","perfil_procesamiento")]
        columns = ",".join('"' + col.replace('"','""') + '"' for col in cols)
        digest.update(json.dumps([name, cols], ensure_ascii=False).encode())
        for row in conn.execute(f"SELECT {columns} FROM {table} ORDER BY {columns}"):
            digest.update(json.dumps(tuple(row), ensure_ascii=False, default=repr).encode())
    return digest.hexdigest()


def migrate(database: Path, plan: list[dict], backup: Path) -> list[str]:
    database = database.resolve(strict=True)
    if backup.resolve() == database:
        raise ValueError("La copia debe ser distinta de SQLite.")
    uri = database.as_uri()
    with closing(sqlite3.connect(uri + "?mode=rw",uri=True)) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        current = audit(conn)
        pending = [r for r in current if r["decision"] == "corregir"]
        if current != plan:
            # Permite repetir un plan ya aplicado, sin tolerar cambios en la evidencia.
            applied = [{**r,"perfil_version":r["perfil_familia"],"decision":"coincide"}
                       if r["decision"] == "corregir" else r for r in plan]
            if current == applied:
                return []
            raise ValueError("El diagnóstico ya no coincide con la base.")
        if not pending:
            return []
        before = normalized_database(conn)
        fd = os.open(backup, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600)
        os.close(fd)
        with closing(sqlite3.connect(uri+"?mode=ro",uri=True)) as source, closing(sqlite3.connect(backup)) as dest:
            source.backup(dest)
            if dest.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or normalized_database(dest) != before:
                raise RuntimeError("La copia no coincide con el estado anterior.")
        for r in pending:
            conn.execute("UPDATE versions SET perfil_procesamiento=? WHERE id=?",
                         (r["perfil_familia"],r["id"]))
        if normalized_database(conn) != before or conn.execute("PRAGMA foreign_key_check").fetchone():
            raise RuntimeError("La migración afectó datos ajenos al perfil.")
        return [r["id"] for r in pending]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path(settings.SQLITE_PATH))
    parser.add_argument("--salida", type=Path, required=True)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--copia", type=Path)
    args = parser.parse_args()
    protected = {args.db.resolve(), *(p.resolve() for p in (args.plan,args.copia) if p)}
    if args.salida.resolve() in protected or bool(args.plan) != bool(args.copia):
        parser.error("Usa rutas distintas. Para aplicar se requieren plan y copia.")
    uri = args.db.resolve(strict=True).as_uri() + "?mode=ro"
    changed = migrate(args.db,json.loads(args.plan.read_text())["versiones"],args.copia) if args.plan else []
    with closing(sqlite3.connect(uri,uri=True)) as conn:
        report = {"versiones":audit(conn),"huella_logica_sin_perfil_version":normalized_database(conn),
                  "actualizadas":changed,"autorizadas":sorted(v.id for v in authorized_versions(args.db))}
    save_report(args.salida, report)
    print(f"{len(report['versiones'])} versiones auditadas, {len(changed)} actualizadas.")


if __name__ == "__main__":
    main()

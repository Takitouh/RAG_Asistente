"""Consolida matrices de cotejo mediante Poppler y una conexión SQLite de solo lectura."""
from __future__ import annotations

import argparse
import csv
import hashlib
import re
import sqlite3
import subprocess
import unicodedata
from collections import Counter
from contextlib import closing
from difflib import SequenceMatcher
from pathlib import Path

DOCS = Path("docs/iteracion_02")
STAGE2 = DOCS / "02_procesamiento_corpus"
PENDING = "Pendiente de revisión humana"
CODE = re.compile(r"\bF\s*[-–]\s*([A-Z]{2,4})\s*[-–]\s*(\d{2,3})\b", re.I)
PARAGRAPH = re.compile(r"^par[aá]grafo\s*(\d+)?[.:]\s*", re.I)
LITERAL = re.compile(r"^([a-z])[.)]\s+", re.I)
PROTECTED = {"no", "salvo", "excepto", "únicamente", "solo", "antes", "después", "sin", "deberá", "podrá", "hasta"}


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def pdf_pages(path: Path) -> list[str]:
    raw = subprocess.check_output(["pdftotext", "-layout", str(path), "-"], text=True)
    return raw.split("\f")[:-1]


def tokens(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFC", text).casefold())


def codes(text: str) -> set[str]:
    return {f"F-{prefix.upper()}-{number}" for prefix, number in CODE.findall(text)}


def printed_page(page: str) -> str:
    found = re.search(r"p[aá]gina\s*:?\s*(\d+)(?:\s+de\s*:?\s*(\d+))?", page, re.I)
    if not found:
        return ""
    following = re.search(r"(?m)^[^\n]*?\bDE:\s*(\d+)\s*$", page[found.end():], re.I)
    total = found[2] or (following[1] if following else "")
    return f"{found[1]}/{total}" if total else found[1]


def source_articles(pages: list[str]) -> dict:
    articles, active = {}, None
    chapter = ""
    for number, page in enumerate(pages, 1):
        for line in page.splitlines():
            line = re.split(r"\s{4,}VIGILADO Ministerio", line)[0].strip()
            if printed_page(line) or line.startswith("Calle de los Estudiantes"):
                break
            if not line or line.startswith("VIGILADO Ministerio"):
                continue
            if match := re.fullmatch(r"CAP[IÍ]TULO\s+([IVXLCDM]+)", line):
                chapter, active = match[1], None
            elif re.match(r"PUB[LÍI]+QUESE|PUBL[IÍ]QUESE", line, re.I):
                active = None
            elif chapter and (match := re.match(r"ART[IÍ]CULO\s+(\d+)[.°º:]\s*(.*)", line, re.I)):
                article = int(match[1])
                if article in articles:
                    raise ValueError(f"Se repite el encabezado de artículo {article} en la extracción.")
                active = {"chapter": chapter, "lines": [], "start": number, "end": number}
                articles[article] = active
                if match[2]:
                    active["lines"].append(match[2])
            elif active is not None:
                active["lines"].append(line)
                active["end"] = number
    if set(articles) != set(range(1, 75)):
        raise ValueError(f"Encabezados inesperados: {sorted(articles)}")
    return articles


def article_matrix(pages: list[str], chunks: list[sqlite3.Row]) -> list[dict]:
    prior = {int(row["numero"]): row for row in read_csv(STAGE2 / "06_matriz_articulos_reglamento_2021.csv")}
    rows = []
    for number, article in source_articles(pages).items():
        indexed = [chunk for chunk in chunks if chunk["articulo_numero"] == number
                   and chunk["articulo_tipo"] == "reglamento"]
        source, paragraphs, literals = [], [], []
        scope, scoped_literals = "cuerpo", []
        for line in article["lines"]:
            if match := PARAGRAPH.match(line):
                scope = match[1] or "sin número"
                paragraphs.append(scope)
                line = line[match.end():]
            if match := LITERAL.match(line):
                literals.append(match[1])
                scoped_literals.append((scope, match[1]))
                line = line[match.end():]
            source.append(line)
        actual = [c["texto"].partition("\n")[2] for c in indexed]
        indexed_literals = []
        cleaned = []
        for chunk, body in zip(indexed, actual):
            if chunk["inciso_marker"]:
                indexed_literals.append(chunk["inciso_marker"])
            for line in body.splitlines():
                if match := LITERAL.match(line.strip()):
                    indexed_literals.append(match[1])
                    line = line.strip()[match.end():]
                cleaned.append(line)
        left, right = tokens(" ".join(source)), tokens(" ".join(cleaned))
        alignment = SequenceMatcher(None, left, right, autojunk=False)
        differences = [(left[i:j], right[k:l]) for tag, i, j, k, l in alignment.get_opcodes() if tag != "equal"]
        missing = [" ".join(a) for a, _ in differences if a]
        additions = [" ".join(b) for _, b in differences if b]
        protected = sorted({word for a, b in differences for word in set(a + b)
                            if word in PROTECTED or word.isdecimal()})
        db_start = min((c["page_start"] for c in indexed), default=0)
        db_end = max((c["page_end"] for c in indexed), default=0)
        notes = []
        if (article["start"], article["end"]) != (db_start, db_end):
            notes.append("Rango físico distinto entre el PDF y SQLite")
        if any(not text.strip() for text in actual):
            notes.append("Fragmento sin cuerpo después del encabezado")
        if any(c["capitulo_romano"] != article["chapter"] for c in indexed):
            notes.append("Capítulo registrado distinto")
        db_par = list(dict.fromkeys(c["paragrafo_numero"] or "sin número" for c in indexed
                                    if c["paragrafo_numero"] or "_par_único" in c["id"]))
        db_lit = [c["inciso_marker"] for c in indexed if c["inciso_marker"]]
        if indexed_literals != literals:
            notes.append("Secuencia total de literales distinta o marcador ambiguo")
        elif db_lit != literals:
            notes.append("Literales conservados en el cuerpo de su parágrafo sin metadato de inciso")
        if db_par != paragraphs:
            notes.append("Marcación de parágrafos distinta; revisar parágrafos sin número y asignación")
        old = prior[number]
        if (int(old["page_start"]), int(old["page_end"])) != (article["start"], article["end"]):
            notes.append("El rango de Etapa 2 difiere de la lectura independiente")
        if len(set(scoped_literals)) < len(scoped_literals):
            notes.append("Literal repetido en el original; preservar secuencia")
        print_start, print_end = (printed_page(pages[n - 1]) for n in (article["start"], article["end"]))
        alerts = [old["flags"], "Revisar términos/números sensibles" if protected else ""]
        rows.append({
            "articulo": number, "capitulo_pdf": article["chapter"],
            "capitulo_sqlite": " | ".join(sorted({c["capitulo_romano"] or "" for c in indexed})),
            "pagina_fisica_inicio": article["start"], "pagina_fisica_fin": article["end"],
            "paginas_impresas": f"{print_start} a {print_end}" if print_start != print_end else print_start,
            "rango_sqlite": f"{db_start}–{db_end}", "rango_etapa2": f'{old["page_start"]}–{old["page_end"]}',
            "paragrafos_pdf": " | ".join(paragraphs), "paragrafos_sqlite": " | ".join(db_par),
            "literales_pdf": " | ".join(f"{scope}.{marker}" for scope, marker in scoped_literals),
            "literales_metadato_sqlite": " | ".join(db_lit),
            "literales_metadato_y_cuerpo_sqlite": " | ".join(indexed_literals),
            "paragrafo_unico_sin_numero_en_metadata": "Sí" if "sin número" in db_par else "",
            "ids_fragmentos": " | ".join(c["id"] for c in indexed),
            "correspondencia_tokens_ordenados_pct": round(100 * alignment.ratio(), 2),
            "posibles_omisiones_pdf": " | ".join(missing),
            "posibles_adiciones_sqlite": " | ".join(additions),
            "terminos_sensibles_en_diferencias": " | ".join(protected),
            "posibles_errores_segmentacion": " | ".join(notes),
            "advertencias": " | ".join(filter(None, alerts)),
            "resultado_automatizado": "Requiere contraste" if differences or notes or any(alerts) else "Concordancia textual",
            "estado_revision_humana": PENDING, "fecha_revision_humana": "", "responsable_revision_humana": "",
            "referencia_registro_revision": "", "observaciones_revision_humana": "",
        })
    return rows


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inventory(database: sqlite3.Connection) -> tuple[list[dict], dict]:
    legacy = {row["codigo"]: row for row in read_csv(STAGE2 / "01_inventario_documental.csv")}
    query = """SELECT v.*, f.codigo, c.nombre AS tipo, d.file_path, d.file_hash
               FROM versions v JOIN families f ON v.family_id=f.id
               JOIN categories c ON f.categoria_id=c.id JOIN documents d ON v.document_id=d.id
               ORDER BY c.nombre DESC, f.codigo, v.anio DESC"""
    rows, extracted = [], {}
    for version in database.execute(query):
        code = version["codigo"]
        agreement = version["numero_acuerdo"]
        key = f"Acuerdo {agreement}" if code == "RTG" else code
        earlier = legacy[key]
        source, copy = Path(earlier["archivo"]), Path(version["file_path"])
        pdf = pdf_pages(source)
        source_hash, stored_hash = digest(source), digest(copy)
        extracted[version["id"]] = pdf
        months = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
        footer = re.search(r"FECHA (?:DE )?APROBACI[ÓO]N:\s*(\w+)\s+(?:de\s+)?(\d{4})", "\n".join(pdf), re.I)
        date = version["fecha_expedicion"]
        if not date and footer and footer[1].lower() in months:
            date = f"{footer[2]}-{months.index(footer[1].lower()) + 1:02d}"
        rows.append({
            "id_version": version["id"], "nombre_documental": earlier["nombre_oficial"],
            "codigo_institucional": key, "codigo_familia": code, "tipo": version["tipo"],
            "version": version["numero_version_institucional"] or version["anio"],
            "fecha_aprobacion_disponible": date,
            "fuente_fecha": "Acuerdo" if code == "RTG" else ("Pie de aprobación del PDF (precisión mensual)" if date else ""),
            "paginas_fisicas": len(pdf), "sha256_pdf_fuente": source_hash,
            "sha256_pdf_registrado": version["file_hash"], "sha256_copia_almacenada": stored_hash,
            "identidad_pdf": "Coincide" if source_hash == version["file_hash"] == stored_hash else "Revisar",
            "procesamiento": version["status"], "revision_tecnica_sqlite": version["estado_revision"],
            "activacion_tecnica": "Activa" if version["is_active"] else "Inactiva",
            "vigencia_registrada_en_sqlite": version["estado_vigencia"],
            "vigencia_institucional": ("Histórico; sustitución documentada en artículos 3 y 72 del RTG 2021"
                                       if agreement == "01-021" else "Confirmación institucional pendiente"),
            "procedencia_documentada": version["procedencia"] or earlier["procedencia"],
            "fuente_pdf": source.as_posix(),
            "fuente_original_formato": next(
                (path.as_posix() for path in Path("documentos_fuente/formatos/originales").glob(source.stem + ".*")),
                "",
            ) if code.startswith("F-") else "",
        })
    return rows, extracted


def token_coverage(needle: str, haystack: str) -> float | str:
    needed = Counter(tokens(needle))
    return round(100 * sum((needed & Counter(tokens(haystack))).values()) / sum(needed.values()), 1) if needed else ""


def documents_matrix(database: sqlite3.Connection, versions: list[dict], extracted: dict) -> tuple[list[dict], list[dict]]:
    rows, references = [], {}
    for version in versions:
        key = version["id_version"]
        code = version["codigo_institucional"]
        if version["codigo_familia"] == "RTG":
            continue
        pages = extracted[key]
        proc = code.startswith("P-DC")
        chunks = database.execute("SELECT * FROM chunks WHERE version_id=? ORDER BY rowid", (key,)).fetchall()
        groups = [[c] for c in chunks] if proc else [
            [c for c in chunks if c["page_start"] <= page <= c["page_end"]]
            for page in range(1, len(pages) + 1)
        ]
        for position, group in enumerate(groups, 1):
            if proc:
                c = group[0]
                start, end, title = c["page_start"], c["page_end"], c["location_hint"]
                section = re.search(r"_subnum_(\d+)_(\d+)_act_(\d+)$", c["id"])
                number = f"{section[1]}.{section[2]}" if section else str(c["articulo_numero"] or "")
                activity = section[3] if section else ""
                body = c["texto"]
                responsible = re.search(r"(?m)^- Responsable:\s*([^\n]*)", body)
                records = re.search(r"(?m)^- Registro:\s*([^\n]*)", body)
                who = responsible[1] if responsible else (body.partition("\n")[2] if number == "4" else "")
                evidence = records[1] if records else ""
                target = body.partition("\n")[2]
                row_type = "Actividad" if activity else "Numeral"
            else:
                start = end = position
                title = " | ".join(c["location_hint"] for c in group)
                number = activity = who = evidence = ""
                target = " ".join(c["texto"].partition("\n")[2] for c in group)
                row_type = "Página de formato"

            source_text = "\n".join(pages[start - 1:end])
            visible = [f"{p}:{printed_page(pages[p - 1])}" for p in range(start, end + 1)
                       if printed_page(pages[p - 1])]
            source_codes = sorted(codes(source_text))
            records_codes = sorted(codes(evidence))
            copied_codes = sorted(codes(target))
            coverage = token_coverage(target, source_text)
            who_coverage = token_coverage(who, source_text)
            records_coverage = token_coverage(evidence, source_text)
            version_val = str(version["version"])
            header_version = re.search(
                r"VERSI[ÓO]N\s*:[ \t]*(?:\n[^\n]*?[ \t]{5,})?(\d+(?:[.,]\d+)?)",
                "\n".join(pages[:2]), re.I,
            )
            if header_version:
                version_check = "Coincide" if float(header_version[1].replace(",", ".")) == float(version_val) else "Difiere"
            else:
                version_check = "Encabezado sin lectura automática"
            heading_match = ""
            if activity:
                label = re.search(r"Actividad\s+\d+\.\s*([^\n]*)", body)
                heading_match = token_coverage(label[1] if label else "", source_text)
            elif proc:
                heading_match = "Detectado" if re.search(rf"(?m)^\s*{re.escape(number)}\.\s+[A-ZÁÉÍÓÚ]", source_text) else "Revisar"
            notes = []
            if code == "F-DC-126" and start == 3:
                notes.append("Comparación visual: rótulo PÁGINA 3 DE 2 en la tercera página física")
            if not group:
                notes.append("Página sin fragmento que la cubra")
            if isinstance(coverage, float) and coverage < 95:
                notes.append("Diferencia de vocabulario en las páginas anotadas; revisar cuerpo o contexto añadido")
            if (activity and (not who or not evidence or who_coverage != 100 or records_coverage != 100)):
                notes.append("Cotejar límites de la fila y asignación responsable/registro")
            if set(records_codes).difference(source_codes):
                notes.append("Código de registro no detectado por Poppler en el rango indicado")
            header = "\n".join(pages[:2])
            code_found = code in codes(header) if not proc else bool(re.search(rf"\b{re.escape(code)}\b", header, re.I))
            if not code_found:
                notes.append("Código de cabecera requiere verificación visual")
            if version_check != "Coincide":
                notes.append("Versión de cabecera requiere verificación")
            rows.append({
                "codigo": code, "version": version_val, "tipo_unidad": row_type,
                "numeral": number, "actividad": activity, "ubicacion_sqlite": title,
                "inicio_fisico": start, "fin_fisico": end, "paginas_impresas_pdf": " | ".join(visible),
                "version_en_cabecera_pdf": header_version[1] if header_version else "",
                "cotejo_version": version_check, "ids_fragmentos": " | ".join(c["id"] for c in group),
                "responsables_sqlite": who, "registros_sqlite": evidence,
                "codigos_registro_sqlite": " | ".join(records_codes),
                "codigos_en_unidad_sqlite": " | ".join(copied_codes),
                "codigos_identificados_en_paginas_pdf": " | ".join(source_codes),
                "presencia_cabecera_o_titulo": heading_match,
                "cobertura_vocabulario_cuerpo_pct": coverage, "cobertura_vocabulario_responsable_pct": who_coverage,
                "cobertura_vocabulario_registros_pct": records_coverage,
                "advertencias": " | ".join(notes),
                "estado_comprobacion": "Requiere contraste" if notes else "Correspondencia por página",
                "estado_revision_humana": PENDING, "observaciones_revision_humana": "",
            })
        if proc:
            for position, page in enumerate(pages, 1):
                for reference in codes(page.replace("-\n", "-")):
                    references.setdefault(reference, {}).setdefault(code, set()).add(position)
    known = {row["codigo_institucional"] for row in versions if row["codigo_institucional"].startswith("F-")}
    return rows, [{
        "codigo": code, "incorporacion": "Incorporado" if code in known else "Referenciado pero no incorporado",
        "localizacion_pdf": " | ".join(f"{doc} fís. {', '.join(map(str, sorted(locations)))}"
                                      for doc, locations in sorted(references.get(code, {}).items())),
        "necesidad_en_alcance": "Pendiente de confirmar" if code not in known else "Dentro del corpus actual",
        "vigencia": "Pendiente de verificar con la institución",
    } for code in sorted(references.keys() | known)]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path("data/db/normativa.db"))
    parser.add_argument("--salida", type=Path, required=True)
    args = parser.parse_args()
    connection = sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)
    with closing(connection) as database:
        database.row_factory = sqlite3.Row
        versions, extracted = inventory(database)
        articles = article_matrix(extracted["uts_tg_2021"], database.execute(
            "SELECT * FROM chunks WHERE version_id='uts_tg_2021' ORDER BY page_start, rowid"
        ).fetchall())
        units, references = documents_matrix(database, versions, extracted)
    args.salida.mkdir(parents=True, exist_ok=True)
    for name, rows in (
        ("01_inventario_documental", versions), ("02_cotejo_74_articulos", articles),
        ("03_procedimientos_formatos", units), ("03_formatos_referenciados", references),
    ):
        write_csv(args.salida / f"{name}.csv", rows)
    print(f"{len(versions)} versiones, {len(articles)} artículos, {len(units)} unidades de procedimientos/formatos, "
          f"{len(references)} códigos de formatos.")


if __name__ == "__main__":
    main()

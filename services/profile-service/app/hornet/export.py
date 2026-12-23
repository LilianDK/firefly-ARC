"""Dateiantworten der API: CSV, JSON und Word."""
from __future__ import annotations

import csv
import io
import json
from datetime import datetime
from urllib.parse import quote

from fastapi import Response

WORD_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

# (Feld, Spaltenüberschrift) im CSV-Export
EXPORT_COLS = [
    ("refnr", "ID"), ("name", "Projektname"), ("kunde", "Auftraggeber"), ("von", "Von"), ("bis", "Bis"),
    ("laufend", "Laufend"), ("volumenPT", "Volumen PT"), ("volumenEUR", "Volumen EUR"),
    ("klassifizierung", "Klassifizierung"), ("abteilung", "Informationsquelle"), ("sharepoint", "SharePoint"),
    ("kritis", "KRITIS-Sektor"), ("themen", "Themen"), ("beschreibung", "Projektbeschreibung"),
    ("situation", "Ausgangssituation"), ("herausforderungen", "Herausforderungen"), ("loesung", "Lösung"),
    ("sonstiges", "Sonstiges"),
]


def _attachment(name: str) -> dict:
    return {"Content-Disposition": f'attachment; filename="{name}"'}


def word_response(data: bytes, name: str) -> Response:
    ascii_name = name.encode("ascii", "replace").decode()
    return Response(data, media_type=WORD_MIME, headers={
        "Content-Disposition": f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(name)}"})


def _csv_cell(r: dict, key: str):
    v = r[key]
    if key == "laufend":
        return "ja" if v else "nein"
    if key == "themen":
        return "; ".join(v)
    if key in ("volumenPT", "volumenEUR"):
        return "" if v is None else str(v).replace(".", ",")
    return v


def csv_response(refs: list[dict]) -> Response:
    """Excel-freundliches CSV: Semikolon, UTF-8 mit BOM."""
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow([title for _, title in EXPORT_COLS])
    for r in refs:
        w.writerow([_csv_cell(r, key) for key, _ in EXPORT_COLS])
    name = f"projektreferenzen-{datetime.now():%Y-%m-%d}.csv"
    return Response("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8", headers=_attachment(name))


def json_response(refs: list[dict]) -> Response:
    data = [{k: v for k, v in r.items() if k != "id"} for r in refs]
    name = f"projektreferenzen-{datetime.now():%Y-%m-%d}.json"
    return Response(json.dumps(data, ensure_ascii=False, indent=2), media_type="application/json",
                    headers=_attachment(name))

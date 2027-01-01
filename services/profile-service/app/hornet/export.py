"""Dateiantworten der API: ODS, YAML, CSV, JSON und Word."""

import csv
import io
import json
from collections.abc import Callable
from datetime import datetime
from urllib.parse import quote

from fastapi import Response

from .. import yaml_datei
from . import ods

WORD_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

# Spalten im ODS- und CSV-Export. Die Überschriften kommen aus den Bezeichnungen, FEST gilt für die übrigen
EXPORT_COLS = ("refnr", "name", "kunde", "von", "bis", "laufend", "volumenPT", "volumenEUR", "klassifizierung", "abteilung",
               "kritis", "themen", "beschreibung", "situation", "herausforderungen", "loesung", "sonstiges")
FEST = {"refnr": "ID", "laufend": "Laufend"}
# Spaltenbreiten in der ODS-Datei in cm
BREITEN = {"refnr": 3.2, "name": 6, "kunde": 5, "von": 2, "bis": 2, "laufend": 2, "volumenPT": 2.4, "volumenEUR": 2.8, "klassifizierung": 3.4,
           "abteilung": 3.4, "kritis": 4.5, "themen": 5}
BREITE_TEXT = 9


def _heading(key: str, namen: Callable[[str], str]) -> str:
    if key in FEST:
        return FEST[key]
    if key.startswith("volumen"):
        return f"{namen('volumen')} {key.removeprefix('volumen')}"
    return namen(f"{key}_kurz" if key in ("klassifizierung", "beschreibung", "situation") else key)


def _attachment(extension: str) -> dict:
    name = f"projektreferenzen-{datetime.now():%Y-%m-%d}.{extension}"
    return {"Content-Disposition": f"attachment; filename=\"{name}\"; filename*=UTF-8''{name}"}


def word_response(data: bytes, name: str) -> Response:
    ascii_name = name.encode("ascii", "replace").decode()
    return Response(data, media_type=WORD_MIME, headers={
        "Content-Disposition": f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(name)}"})


def _cell(r: dict, key: str):
    v = r[key]
    if key == "laufend":
        return "ja" if v else "nein"
    if key == "themen":
        return "; ".join(v)
    return v


def _csv_cell(r: dict, key: str):
    v = _cell(r, key)
    if key in ("volumenPT", "volumenEUR"):
        return "" if v is None else str(v).replace(".", ",")
    return v


def csv_response(refs: list[dict], namen: Callable[[str], str]) -> Response:
    """Excel-freundliches CSV: Semikolon, UTF-8 mit BOM. ``namen``: Schlüssel -> Bezeichnung."""
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow([_heading(key, namen) for key in EXPORT_COLS])
    for r in refs:
        w.writerow([_csv_cell(r, key) for key in EXPORT_COLS])
    return Response("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8", headers=_attachment("csv"))


def ods_response(refs: list[dict], namen: Callable[[str], str]) -> Response:
    """OpenDocument-Tabelle mit denselben Spalten wie das CSV. ``namen``: Schlüssel -> Bezeichnung."""
    data = ods.render("Projektreferenzen", [_heading(key, namen) for key in EXPORT_COLS], [BREITEN.get(key, BREITE_TEXT) for key in EXPORT_COLS],
                      [[_cell(r, key) for key in EXPORT_COLS] for r in refs])
    return Response(data, media_type=ods.MIME, headers=_attachment("ods"))


def yaml_response(refs: list[dict]) -> Response:
    """Feste Feldnamen wie im Datenmodell und in der API, damit andere Programme sich darauf verlassen können."""
    data = [{key: r[key] for key in (*EXPORT_COLS, "createdAt", "updatedAt")} for r in refs]
    return Response(yaml_datei.dump(data), media_type=yaml_datei.MIME, headers=_attachment("yaml"))


def json_response(refs: list[dict]) -> Response:
    data = [{k: v for k, v in r.items() if k != "id"} for r in refs]
    return Response(json.dumps(data, ensure_ascii=False, indent=2), media_type="application/json", headers=_attachment("json"))

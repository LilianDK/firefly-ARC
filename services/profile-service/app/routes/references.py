"""hornet: Projektreferenzen lesen, pflegen, importieren und herunterladen. Alle Angemeldeten dürfen alles."""

import logging
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, UploadFile
from pydantic import ValidationError

from .. import bilingual, jobs, llm_settings, tracing, uploads
from ..auth import current_user
from ..hornet import begriffe, document, store, takeover, uebersetzung
from ..hornet.export import csv_response, json_response, ods_response, word_response, yaml_response
from ..hornet.formatierung import slug
from ..hornet.models import AbteilungIn, AuswahlIn, Referenz, ReferenzIn, UmbenennenIn
from ..hornet.steckbrief_docx import steckbriefe_docx

log = logging.getLogger("profile-service")

router = APIRouter(dependencies=[Depends(current_user)])


def text_language(x_language: str | None = Header(None, description="Sprache der Texte: de oder en")) -> str:
    return bilingual.language(x_language)


def _found(ref: dict | None) -> dict:
    if ref is None:
        raise HTTPException(404, "Referenz nicht gefunden")
    return ref


# ---------------------------------------------------------------- Referenzen


@router.get("/api/referenzen", response_model=list[Referenz])
async def list_references(
    q: str = Query("", max_length=200, description="Stichwortsuche"),
    einheit: Literal["PT", "EUR"] | None = None,
    lang: str = Depends(text_language),
):
    return await store.find(q, einheit, lang=lang)


@router.post("/api/referenzen", response_model=Referenz, status_code=201)
async def create_reference(data: ReferenzIn, lang: str = Depends(text_language), user: str = Depends(current_user)):
    return await store.insert(data, lang=lang, user=user)


@router.get("/api/referenzen/{ref_id}", response_model=Referenz)
async def get_reference(ref_id: str, lang: str = Depends(text_language)):
    return _found(await store.get(ref_id, lang))


@router.get("/api/referenzen/{ref_id}/uebersetzungen")
async def list_translations(ref_id: str):
    """Herkunft der Übersetzungen: Quelle, Übersetzung, Richtung, Zeit, Modell, Version der Anweisung und Person."""
    _found(await store.get(ref_id))
    return await uebersetzung.protokoll(ref_id)


@router.put("/api/referenzen/{ref_id}", response_model=Referenz)
async def update_reference(
    ref_id: str, data: ReferenzIn, lang: str = Depends(text_language), user: str = Depends(current_user)
):
    return _found(await store.update(ref_id, data, lang, user))


@router.delete("/api/referenzen/{ref_id}", status_code=204)
async def delete_reference(ref_id: str, user: str = Depends(current_user)):
    ref = _found(await store.get(ref_id))
    await store.delete(ref_id)
    log.info("%s löscht die Projektreferenz %s", user, ref["refnr"])


# ---------------------------------------------------------------- Word


@router.get("/api/referenzen/{ref_id}/steckbrief.docx")
async def download_reference(ref_id: str):
    """Eine Referenz als Word-Datei (Steckbrief)."""
    ref = _found(await store.get(ref_id))
    return word_response(steckbriefe_docx([ref], (await begriffe.laden()).name), f"{ref['refnr']}-{slug(ref['name'])}.docx")


@router.post("/api/steckbriefe.docx")
async def download_references(data: AuswahlIn):
    """Mehrere Referenzen (z. B. die gemerkten) in einer Word-Datei, ein Steckbrief je Seite."""
    refs = sorted(await store.by_ids(data.ids), key=lambda ref: ref["refnr"])
    if not refs:
        raise HTTPException(404, "Keine der gemerkten Referenzen gefunden")
    return word_response(steckbriefe_docx(refs, (await begriffe.laden()).name), f"hornet-arc-steckbriefe-{datetime.now():%Y-%m-%d}.docx")


# ---------------------------------------------------------------- Datenpflege, Import, Export


@router.get("/api/pflege/abteilungen")
async def list_departments():
    """Alle verwendeten oder angelegten Abteilungskürzel mit der Zahl der Referenzen."""
    return await store.count_abteilungen()


@router.post("/api/pflege/abteilungen", status_code=201)
async def add_department(data: AbteilungIn, user: str = Depends(current_user)):
    """Ein Abteilungskürzel anlegen, auch wenn es noch keine Referenz verwendet."""
    if not await store.add_abteilung(data.kuerzel):
        raise HTTPException(409, f"Das Kürzel „{data.kuerzel}“ gibt es schon.")
    log.info("%s legt das Abteilungskürzel „%s“ an", user, data.kuerzel)
    return await store.count_abteilungen()


@router.delete("/api/pflege/abteilungen")
async def delete_department(kuerzel: str, user: str = Depends(current_user)):
    """Ein Abteilungskürzel löschen, das keine Referenz verwendet."""
    if not await store.delete_abteilung(kuerzel):
        raise HTTPException(409, f"Das Kürzel „{kuerzel}“ steht noch in Referenzen.")
    log.info("%s löscht das Abteilungskürzel „%s“", user, kuerzel)
    return await store.count_abteilungen()


@router.post("/api/pflege/abteilung-umbenennen")
async def rename_department(data: UmbenennenIn, user: str = Depends(current_user)):
    """Ein Abteilungskürzel in allen Referenzen umbenennen (z. B. nach einer Umorganisation)."""
    neu = data.neu.strip()
    if not neu:
        raise HTTPException(422, "Das neue Kürzel darf nicht leer sein.")
    changed = await store.rename_abteilung(data.alt, neu)
    log.info("%s benennt das Abteilungskürzel „%s“ in „%s“ um (%s Referenzen)", user, data.alt, neu, changed)
    return {"geaendert": changed}


@router.post("/api/import")
async def import_references(items: list[dict]):
    """Liste von Referenzen im Format des JSON-Exports anlegen. Jede bekommt eine neue Nummer."""
    imported, errors = 0, []
    for index, raw in enumerate(items):
        try:
            data = ReferenzIn.model_validate({k: v for k, v in raw.items() if k in ReferenzIn.model_fields})
            await store.insert(data, store.parse_time(raw.get("createdAt")))
        except (ValidationError, begriffe.UngueltigerWert) as exc:
            errors.append({"index": index, "fehler": str(exc)})
            continue
        imported += 1
    return {"importiert": imported, "fehler": errors}


@router.get("/api/export.ods")
async def export_ods():
    """Alle Referenzen als OpenDocument-Tabelle, z. B. für LibreOffice und Excel."""
    return ods_response(await store.find(), (await begriffe.laden()).name)


@router.get("/api/export.yaml")
async def export_yaml():
    return yaml_response(await store.find())


@router.get("/api/export.csv")
async def export_csv():
    return csv_response(await store.find(), (await begriffe.laden()).name)


@router.get("/api/export.json")
async def export_json():
    return json_response(await store.find())


@router.get("/api/uebernahme")
async def takeover_state():
    """Steht die einmalige Übernahme aus der früheren hornet-Anwendung noch aus?"""
    return {"offen": await takeover.pending()}


# ---------------------------------------------------------------- Dokument auslesen


@router.post("/api/dokument-auslesen")
async def read_document(file: UploadFile, lang: str = Depends(text_language), user: str = Depends(current_user)):
    """PDF/Word lesen und Formularwerte vorschlagen lassen: {felder}. Gespeichert wird nichts. Dauert es länger: 202, siehe ``jobs.py``."""
    content = await uploads.read(file)
    return await jobs.start(user, _read_document(content, file.filename, file.content_type, lang, user))


async def _read_document(content: bytes, filename: str | None, content_type: str | None, lang: str, user: str) -> dict:
    settings = llm_settings.current()
    with tracing.trace(
        "referenz-dokument",
        user_id=user,
        tags=["hornet", settings.provider],
        input=tracing.content({"filename": filename}),
        metadata={"bytes": len(content), "contentType": content_type},
    ) as span:
        text = await uploads.extract_text(filename or "upload", content, content_type)
        fields = await document.suggest(text, settings, await begriffe.laden(), lang)
        span.update(output=tracing.content(fields))
    return {"felder": fields}

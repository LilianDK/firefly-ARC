"""Das eigene Profil lesen, speichern und aus einem Lebenslauf vorbefüllen."""

import logging
from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, UploadFile

from .. import cv_import, llm_settings, tracing, uploads
from ..auth import current_user
from ..db import database
from ..profiles import out, save_standard

log = logging.getLogger("profile-service")

router = APIRouter()


@router.get("/api/me")
async def get_my_profile(user: str = Depends(current_user)):
    """Das eigene Profil. 404, solange noch nichts gespeichert wurde."""
    doc = await database.profiles.find_one({"ownerId": user})
    if doc is None:
        raise HTTPException(404, "Noch kein Profil gespeichert")
    return out(doc)


@router.put("/api/me")
async def save_my_profile(body: Any = Body(...), user: str = Depends(current_user)):
    """Eigenes Profil anlegen oder vollständig ersetzen (beide Sprachen)."""
    return out(await save_standard(user, body))


@router.post("/api/me/import")
async def import_cv(file: UploadFile, user: str = Depends(current_user)):
    """Initial Load: Lebenslauf (PDF/Word) hochladen und als Profilentwurf zurückbekommen.

    Die Datei geht an den Text-Extraktor, der Text an das LLM. Gespeichert wird hier
    noch nichts: Die Oberfläche zeigt den Entwurf, gespeichert wird mit PUT /api/me.
    """
    content = await uploads.read(file)
    settings = llm_settings.current()
    with tracing.trace(
        "lebenslauf-import",
        user_id=user,
        tags=["import", settings.provider],
        input=tracing.content({"filename": file.filename}),
        metadata={"bytes": len(content), "contentType": file.content_type, "llmProvider": settings.provider, "llmModel": settings.model},
    ) as span:
        text = await cv_import.extract_text(file.filename or "upload", content, file.content_type)
        log.info("Import für %s: %s Zeichen Text, LLM %s (%s)", user, len(text), settings.provider, settings.model)
        draft = await cv_import.map_cv_text(text, settings)
        span.update(output=tracing.content(draft), metadata={"characters": len(text)})
    return {**draft, "source": {"filename": file.filename, "characters": len(text)}}

"""Hochgeladene Dateien einlesen."""

from fastapi import HTTPException, UploadFile

from . import config


async def read(file: UploadFile) -> bytes:
    limit = config.MAX_UPLOAD_MB * 1024 * 1024
    content = await file.read(limit + 1)
    if not content:
        raise HTTPException(400, "Die Datei ist leer.")
    if len(content) > limit:
        raise HTTPException(413, f"Die Datei ist zu groß (maximal {config.MAX_UPLOAD_MB} MB).")
    return content

"""Hochgeladene Dateien einlesen und ihren Text auslesen lassen."""

import logging

import httpx
from fastapi import HTTPException, UploadFile

from . import config, tracing

log = logging.getLogger("profile-service.import")

MAX_TEXT_CHARS = 200_000


async def read(file: UploadFile) -> bytes:
    limit = config.MAX_UPLOAD_MB * 1024 * 1024
    content = await file.read(limit + 1)
    if not content:
        raise HTTPException(400, "Die Datei ist leer.")
    if len(content) > limit:
        raise HTTPException(413, f"Die Datei ist zu groß (maximal {config.MAX_UPLOAD_MB} MB).")
    return content


async def extract_text(filename: str, content: bytes, content_type: str | None) -> str:
    """Text aus PDF oder Word über den Text-Extraktor."""
    with tracing.observation("text-extraktion", metadata={"bytes": len(content), "contentType": content_type}) as span:
        text = await _extract_text(filename, content, content_type)
        span.update(output=tracing.content(text), metadata={"characters": len(text)})
    return text


async def _extract_text(filename: str, content: bytes, content_type: str | None) -> str:
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                f"{config.EXTRACTOR_URL}/extract",
                files={"file": (filename or "upload", content, content_type or "application/octet-stream")},
            )
    except httpx.HTTPError as exc:
        log.error("Text-Extraktor nicht erreichbar: %s", exc)
        raise HTTPException(502, "Der Text-Extraktor ist nicht erreichbar.")
    if resp.status_code >= 400:
        try:
            detail = resp.json().get("detail")
        except ValueError:
            detail = None
        raise HTTPException(resp.status_code if resp.status_code < 500 else 502, detail or "Die Datei konnte nicht gelesen werden.")
    text = resp.json().get("text", "")
    if len(text) > MAX_TEXT_CHARS:
        raise HTTPException(413, "Das Dokument enthält zu viel Text.")
    return text

"""Hilfe beim Schreiben: Korrekturvorschläge und Übersetzung einzelner Felder."""

import asyncio
from typing import Any, Coroutine

from fastapi import APIRouter, Body, Depends, HTTPException, Request

from .. import llm_settings, proofread, translate
from ..auth import current_user
from ..profiles import LANGUAGES

router = APIRouter()


def _text_and_lang(body: Any, max_chars: int) -> tuple[str, str]:
    fields = body if isinstance(body, dict) else {}
    text, lang = fields.get("text"), fields.get("lang")
    if lang not in LANGUAGES:
        raise HTTPException(400, "„lang“ muss de oder en sein")
    if not isinstance(text, str) or not text.strip() or len(text) > max_chars:
        raise HTTPException(400, f"„text“ muss 1 bis {max_chars} Zeichen haben")
    return text, lang


async def _until_disconnect(request: Request, work: Coroutine) -> Any:
    """Bricht der Browser ab, weil weitergetippt wurde, endet auch die Anfrage an das LLM.

    Sonst rechnet ein Modell ohne Grafikkarte an längst überholten Texten weiter.
    """
    task = asyncio.create_task(work)
    try:
        while not (await asyncio.wait({task}, timeout=0.5))[0]:
            if await request.is_disconnected():
                raise HTTPException(499, "Abgebrochen")
        return task.result()
    finally:
        task.cancel()


@router.post("/api/proofread")
async def proofread_text(request: Request, body: Any = Body(...), _user: str = Depends(current_user)):
    """Eine Zeile oder einen Satz prüfen: {text, lang} -> {corrections: [{start, end, original, replacement}]}."""
    text, lang = _text_and_lang(body, proofread.MAX_CHARS)
    return {"corrections": await _until_disconnect(request, proofread.proofread(text, lang, llm_settings.current()))}


@router.post("/api/translate")
async def translate_text(request: Request, body: Any = Body(...), _user: str = Depends(current_user)):
    """Text eines Feldes übersetzen: {text, lang} -> {text}. ``lang`` ist die Zielsprache."""
    text, lang = _text_and_lang(body, translate.MAX_CHARS)
    return {"text": await _until_disconnect(request, translate.translate(text, lang, llm_settings.current()))}

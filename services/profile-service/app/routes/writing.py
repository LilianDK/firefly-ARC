"""Hilfe beim Schreiben: Korrekturvorschläge, Übersetzung und Formulierungsvorschläge."""

import asyncio
import re
from typing import Annotated, Any, Coroutine
from uuid import uuid4

from fastapi import APIRouter, Body, Depends, HTTPException, Request

from .. import llm_settings, proofread, translate
from ..auth import current_user
from ..hornet import formulierung
from ..profiles import LANGUAGES
from .references import text_language

router = APIRouter(dependencies=[Depends(current_user)])


def _json_object(body: Any = Body(...)) -> dict:
    """Alles außer einem Objekt gilt als leer und fällt bei der Prüfung der Felder auf."""
    return body if isinstance(body, dict) else {}


Fields = Annotated[dict, Depends(_json_object)]


def _lang(fields: dict) -> str:
    if fields.get("lang") not in LANGUAGES:
        raise HTTPException(400, "„lang“ muss de oder en sein")
    return fields["lang"]


async def _until_disconnect(request: Request, work: Coroutine) -> Any:
    """Bricht der Browser ab, weil weitergetippt oder abgebrochen wurde, endet auch die Anfrage an das LLM.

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
async def proofread_text(request: Request, fields: Fields):
    """Eine Zeile oder einen Satz prüfen: {text, lang} -> {corrections: [{start, end, original, replacement}]}."""
    lang, text = _lang(fields), fields.get("text")
    if not isinstance(text, str) or not text.strip() or len(text) > proofread.MAX_CHARS:
        raise HTTPException(400, f"„text“ muss 1 bis {proofread.MAX_CHARS} Zeichen haben")
    return {"corrections": await _until_disconnect(request, proofread.proofread(text, lang, llm_settings.current()))}


def _texts(value: Any) -> dict[str, str]:
    """Texte prüfen. Die Schlüssel landen im Antwortschema, deshalb nur einfache Namen."""
    if not isinstance(value, dict) or not 0 < len(value) <= translate.MAX_TEXTS:
        raise HTTPException(400, f"„texts“ muss 1 bis {translate.MAX_TEXTS} Texte enthalten")
    if not all(re.fullmatch(r"\w{1,60}", key) and isinstance(text, str) and text.strip() for key, text in value.items()):
        raise HTTPException(400, "„texts“ darf nur Texte unter einfachen Namen enthalten")
    if sum(map(len, value.values())) > translate.MAX_CHARS:
        raise HTTPException(400, f"„texts“ darf zusammen höchstens {translate.MAX_CHARS} Zeichen haben")
    return value


@router.post("/api/translate")
async def translate_texts(request: Request, fields: Fields, user: str = Depends(current_user)):
    """Texte eines Abschnitts übersetzen: {texts: {name: text}, lang, source, run} -> {texts}. ``lang`` ist die Zielsprache.

    ``run`` ist die Kennung des Durchgangs. Alle Abschnitte eines Durchgangs ergeben einen Eintrag der Herkunft."""
    lang, texts, settings = _lang(fields), _texts(fields.get("texts")), llm_settings.current()
    run, source = fields.get("run") or uuid4().hex, fields.get("source") or next(code for code in LANGUAGES if code != lang)
    if not isinstance(run, str) or not re.fullmatch(r"[\w-]{1,60}", run) or source not in LANGUAGES:
        raise HTTPException(400, "„run“ oder „source“ ist ungültig")
    done = await _until_disconnect(request, translate.translate(texts, lang, settings))
    await translate.note(user, run, source, lang, len(done), settings.model)
    return {"texts": done}


@router.get("/api/translations")
async def translations(user: str = Depends(current_user)):
    """Herkunft der Übersetzungen des eigenen Lebenslaufs: [{source, target, count, model, prompt_version, at, user}], ohne Texte."""
    return await translate.lineage(user)


@router.post("/api/formulierungen")
async def suggest_wording(request: Request, fields: Fields, lang: str = Depends(text_language)):
    """Grobe Notizen eines Feldes einer Projektreferenz ausformulieren: {feld, text} -> {vorschlaege: [{fassung, text, neueZahlen}]}.

    Die Vorschläge sind in der Sprache aus dem Header ``X-Language``."""
    feld, text = fields.get("feld"), fields.get("text")
    if not isinstance(feld, str) or feld not in formulierung.FELDER:
        raise HTTPException(400, f"„feld“ muss eines von {', '.join(formulierung.FELDER)} sein")
    if not isinstance(text, str) or not text.strip():
        raise HTTPException(400, "„text“ darf nicht leer sein")
    if len(text) > formulierung.MAX_CHARS:
        raise HTTPException(400, f"Der Text ist zu lang für Formulierungsvorschläge (höchstens {formulierung.MAX_CHARS} Zeichen).")
    return {"vorschlaege": await _until_disconnect(request, formulierung.suggest(feld, text, llm_settings.current(), lang))}

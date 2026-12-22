"""Initial Load: Lebenslauf (PDF/Word) -> Text-Extraktor -> LLM -> Profilfelder (DE + EN).

Das Zielschema steht in ``cv_schema.py``, die LLM-Anbindung in ``cv_llm.py``.
"""

import logging
import re
from typing import Any

import httpx
from fastapi import HTTPException

from . import config, cv_llm, tracing
from .llm_settings import LlmSettings
from .profiles import LANGUAGES

log = logging.getLogger("profile-service.import")

MAX_TEXT_CHARS = 200_000

# ---------------------------------------------------------------- Text-Extraktor


async def extract_text(filename: str, content: bytes, content_type: str | None) -> str:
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
        raise HTTPException(413, "Das Dokument enthält zu viel Text für einen Lebenslauf.")
    return text


# ---------------------------------------------------------------- Nachbearbeitung

_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_MONTH_KEYS = {"from", "to", "date", "validUntil"}
_BULLET_RE = re.compile(r"^\s*[-•·▪*]\s*")


def _clean(value: Any, key: str = "") -> Any:
    """Leere Werte entfernen, Datumsangaben prüfen, Aufzählungszeichen entfernen."""
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            cleaned = _clean(v, k)
            if cleaned in ("", None, False, [], {}) and k not in ("personal", "languages", "digitalSkills"):
                continue
            out[k] = cleaned if cleaned is not None else ""
        return out
    if isinstance(value, list):
        items = [_clean(v) for v in value]
        return [i for i in items if i not in ("", None, {}, [])]
    if isinstance(value, str):
        text = value.strip()
        if key in _MONTH_KEYS and text and not _MONTH_RE.match(text):
            return ""
        if "\n" in text:
            text = "\n".join(_BULLET_RE.sub("", line).rstrip() for line in text.splitlines() if line.strip())
        return text
    return value


def normalize(raw: dict) -> dict:
    result = {lang: _clean(raw.get(lang) or {}) for lang in LANGUAGES}
    # laufende Tätigkeiten haben kein Enddatum
    for cv in result.values():
        for section in ("work", "education", "projects", "memberships"):
            for item in cv.get(section) or []:
                if item.get("current"):
                    item.pop("to", None)
        cv.setdefault("languages", {}).setdefault("other", [])
        cv["languages"].setdefault("motherTongues", [])
    # Name und Titel gelten für beide Sprachen
    de_p, en_p = result["de"].setdefault("personal", {}), result["en"].setdefault("personal", {})
    for key in ("title", "firstName", "lastName"):
        value = de_p.get(key) or en_p.get(key)
        for p in (de_p, en_p):
            if value:
                p[key] = value
            else:
                p.pop(key, None)
    return result


async def map_cv_text(text: str, settings: LlmSettings) -> dict:
    """Text eines Lebenslaufs den Profilfeldern zuordnen: {de, en}."""
    raw = await cv_llm.extract_cv(text, settings)
    with tracing.observation("nachbearbeitung") as span:
        result = normalize(raw)
        span.update(output=tracing.content(result))
    return result

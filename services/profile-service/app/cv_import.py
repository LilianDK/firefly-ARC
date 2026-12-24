"""Initial Load: Text eines Lebenslaufs -> LLM -> Profilfelder (DE + EN).

Den Text liest ``uploads.py`` aus der Datei. Das Zielschema steht in ``cv_schema.py``, die LLM-Anbindung in ``cv_llm.py``.
"""

import re
from typing import Any

from . import cv_llm, tracing
from .llm_settings import LlmSettings
from .profiles import LANGUAGES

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

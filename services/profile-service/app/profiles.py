"""Gemeinsames für alle Profil-Endpunkte: Prüfung, Ausgabe und das Standardprofil."""

from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException
from pymongo import ReturnDocument

from .db import database

LANGUAGES = ("de", "en")
LANGUAGE_NAMES = {"de": "Deutsch", "en": "Englisch"}


def _check_keys(value: Any) -> None:
    """Keine MongoDB-Operatoren oder Punkt-Pfade als Feldnamen zulassen."""
    if isinstance(value, dict):
        for key, inner in value.items():
            if not isinstance(key, str) or key.startswith("$") or "." in key:
                raise HTTPException(400, f"Ungültiger Feldname: {key}")
            _check_keys(inner)
    elif isinstance(value, list):
        for inner in value:
            _check_keys(inner)


def clean(body: Any) -> dict:
    if not isinstance(body, dict):
        raise HTTPException(400, "Profil muss ein JSON-Objekt sein")
    doc = {}
    for lang in LANGUAGES:
        cv = body.get(lang) or {}
        if not isinstance(cv, dict):
            raise HTTPException(400, f"„{lang}“ muss ein JSON-Objekt sein")
        _check_keys(cv)
        doc[lang] = cv

    def has_name(cv: dict) -> bool:
        personal = cv.get("personal") if isinstance(cv.get("personal"), dict) else {}
        return bool(str(personal.get("firstName") or "").strip() or str(personal.get("lastName") or "").strip())

    if not any(has_name(doc[lang]) for lang in LANGUAGES):
        raise HTTPException(400, "Bitte mindestens Vor- oder Nachnamen angeben")
    return doc


def now_utc() -> datetime:
    # MongoDB speichert Millisekunden: gleich passend runden
    now = datetime.now(timezone.utc)
    return now.replace(microsecond=now.microsecond // 1000 * 1000)


def out(doc: dict) -> dict:
    result = {"ownerId": doc["ownerId"]}
    for lang in LANGUAGES:
        result[lang] = doc.get(lang) or {}
    for key in ("createdAt", "updatedAt"):
        if isinstance(doc.get(key), datetime):
            result[key] = doc[key].isoformat()
    return result


async def save_standard(user: str, body: Any) -> dict:
    """Standardprofil anlegen oder vollständig ersetzen (beide Sprachen)."""
    now = now_utc()
    return await database.profiles.find_one_and_update(
        {"ownerId": user},
        {"$set": {**clean(body), "updatedAt": now}, "$setOnInsert": {"ownerId": user, "createdAt": now}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )

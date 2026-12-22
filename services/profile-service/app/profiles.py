"""Gemeinsames für alle Profil-Endpunkte: Anmeldung, Prüfung und Ausgabe eines Profils."""

from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, Request

from . import config

LANGUAGES = ("de", "en")


def current_user(request: Request) -> str:
    """Ermittelt den angemeldeten Mitarbeiter.

    Heute: Header (Standard ``X-User-Id``) oder ``DEFAULT_USER_ID``.
    Später: ein Login-Proxy vor dem Service setzt den Header, ``DEFAULT_USER_ID`` wird geleert.
    """
    user = (request.headers.get(config.USER_HEADER) or config.DEFAULT_USER_ID or "").strip()
    if not user:
        raise HTTPException(401, "Nicht angemeldet")
    if len(user) > 200:
        raise HTTPException(400, "Ungültige Benutzerkennung")
    return user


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

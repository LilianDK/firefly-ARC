"""Anbindung an hornet-ARC (Projektreferenzen), nur lesend.

Mitarbeitende suchen hier ihr Projekt und verknüpfen es mit dem eigenen Profil.
Die Verknüpfung (hornet-ID) steht im Profil am jeweiligen Projekteintrag; Titel,
Zeitraum usw. kommen aus hornet, selbst geschrieben wird nur die Eigenleistung (STAR).
"""

import logging
from typing import Any

import httpx
from fastapi import HTTPException

from . import config

log = logging.getLogger("profile-service")

MAX_RESULTS = 20
MAX_LOOKUP = 200
# In hornet als vertraulich eingestufte Projekte: Auftraggeber und Beschreibung nicht in den Lebenslauf
PUBLIC_IN_CV = ("Öffentlich", "Intern")


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def project(ref: dict) -> dict:
    """Referenz aus hornet auf die Felder verkleinern, die firefly braucht (ohne Volumen, SharePoint usw.)."""
    level = _text(ref.get("klassifizierung"))
    return {
        "id": _text(ref.get("id")),
        "refnr": _text(ref.get("refnr")),
        "title": _text(ref.get("name")),
        "customer": _text(ref.get("kunde")),
        "from": _text(ref.get("von")),
        "to": _text(ref.get("bis")),
        "current": ref.get("laufend") is True,
        "summary": _text(ref.get("beschreibung")),
        "classification": level,
        # Unbekannte oder fehlende Einstufung zählt als vertraulich
        "confidential": level not in PUBLIC_IN_CV,
        # Nur zur Orientierung beim Schreiben, wird nicht im Profil gespeichert
        "context": {
            "situation": _text(ref.get("situation")),
            "challenges": _text(ref.get("herausforderungen")),
            "solution": _text(ref.get("loesung")),
        },
    }


async def _fetch(q: str = "") -> list[dict]:
    if not config.HORNET_URL:
        raise HTTPException(503, "Die Anbindung an hornet ist nicht eingerichtet (HORNET_URL).")
    try:
        async with httpx.AsyncClient(timeout=config.HORNET_TIMEOUT, verify=config.HORNET_VERIFY_TLS) as client:
            resp = await client.get(f"{config.HORNET_URL}/api/referenzen", params={"q": q} if q else None)
        resp.raise_for_status()
        body = resp.json()
        if not isinstance(body, list):
            raise ValueError("Liste erwartet")
    except (httpx.HTTPError, httpx.InvalidURL, ValueError) as exc:
        log.warning("hornet unter %s: %s: %s", config.HORNET_URL, type(exc).__name__, exc)
        raise HTTPException(502, "hornet ist zurzeit nicht erreichbar.") from exc
    return [p for p in (project(ref) for ref in body if isinstance(ref, dict)) if p["id"] and p["title"]]


async def search(q: str) -> dict:
    """Stichwortsuche wie in hornet: alle Begriffe müssen vorkommen. Ohne Begriff die neuesten Projekte."""
    found = await _fetch(q.strip())
    return {"projects": found[:MAX_RESULTS], "total": len(found)}


async def lookup(ids: Any) -> dict:
    """Aktueller Stand verknüpfter Projekte; ``missing``: in hornet nicht mehr vorhanden."""
    if not isinstance(ids, list) or len(ids) > MAX_LOOKUP or not all(isinstance(i, str) and i for i in ids):
        raise HTTPException(400, f"„ids“ muss eine Liste mit höchstens {MAX_LOOKUP} Kennungen sein")
    if not ids:
        return {"projects": [], "missing": []}
    known = {p["id"]: p for p in await _fetch()}
    wanted = list(dict.fromkeys(ids))
    return {"projects": [known[i] for i in wanted if i in known], "missing": [i for i in wanted if i not in known]}

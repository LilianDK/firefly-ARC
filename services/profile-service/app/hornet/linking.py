"""Projektreferenzen für das eigene Profil: suchen und verknüpfte Projekte abgleichen.

Die Verknüpfung (Kennung der Referenz) steht im Profil am jeweiligen Projekteintrag; Titel,
Zeitraum usw. kommen aus der Referenz, selbst geschrieben wird nur die Eigenleistung (STAR).
"""

from typing import Any

from fastapi import HTTPException

from . import begriffe, store, takeover

MAX_RESULTS = 20
MAX_LOOKUP = 200


def project(ref: dict, listen: begriffe.Begriffe) -> dict:
    """Referenz auf die Felder verkleinern, die das Profil braucht (ohne Volumen, Informationsquelle usw.)."""
    level = ref["klassifizierung"]
    return {
        "id": ref["id"],
        "refnr": ref["refnr"],
        "title": ref["name"],
        "customer": ref["kunde"],
        "from": ref["von"],
        "to": ref["bis"],
        "current": ref["laufend"],
        "summary": ref["beschreibung"],
        "classification": level,
        "confidential": listen.vertraulich(level),
        # Nur zur Orientierung beim Schreiben, wird nicht im Profil gespeichert
        "context": {"situation": ref["situation"], "challenges": ref["herausforderungen"], "solution": ref["loesung"]},
    }


async def search(q: str) -> dict:
    """Stichwortsuche: alle Begriffe müssen vorkommen. Ohne Begriff die neuesten Projekte."""
    listen = await begriffe.laden()
    return {"projects": [project(ref, listen) for ref in await store.find(q, limit=MAX_RESULTS)], "total": await store.count(q)}


async def lookup(ids: Any) -> dict:
    """Aktueller Stand verknüpfter Projekte; ``missing``: inzwischen gelöscht."""
    if not isinstance(ids, list) or len(ids) > MAX_LOOKUP or not all(isinstance(i, str) and i for i in ids):
        raise HTTPException(400, f"„ids“ muss eine Liste mit höchstens {MAX_LOOKUP} Kennungen sein")
    wanted = list(dict.fromkeys(ids))
    listen = await begriffe.laden()
    known = {ref["id"]: project(ref, listen) for ref in await store.by_ids(wanted)}
    missing = [i for i in wanted if i not in known]
    # Vor der Übernahme aus dem bisherigen hornet fehlen Referenzen nur vorläufig
    if missing and await takeover.pending():
        missing = []
    return {"projects": [known[i] for i in wanted if i in known], "missing": missing}

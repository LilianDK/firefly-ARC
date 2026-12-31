"""Beide Sprachen der Referenztexte: Speicher in MongoDB und Verbindung zum Sprachmodell. Die Regeln stehen in bilingual.py.

Die Felder der Referenz behalten die deutsche Fassung. Suche, Export, Word-Steckbrief und Profile lesen dort weiter.
Der Stand je Feld liegt in ``translations`` an der Referenz, jede fertige Übersetzung zusätzlich in ``translation_log``.
"""

import asyncio
from collections.abc import Coroutine

from fastapi import HTTPException
from pymongo import DESCENDING

from .. import bilingual, llm, llm_settings
from ..db import database

# Projektname, Auftraggeber, Kürzel und Links gehören nicht dazu: Namen und Kennungen werden nicht übersetzt
FELDER = ("beschreibung", "situation", "herausforderungen", "loesung", "sonstiges")
_LOG_FELDER = ("source", "de", "en", "model", "prompt_version", "user", "at")


def eingabe(alt: dict, neu: dict, lang: str, user: str, geaendert: list[str] | None = None) -> dict:
    """``neu`` so, wie es gespeichert wird: Referenzfelder auf Deutsch, dazu ``translations``.

    ``geaendert``: Felder, die jemand im Formular wirklich geändert hat. Ohne Angabe zählt der Vergleich mit dem bisher
    gezeigten Text."""
    stand, ergebnis = dict(alt.get("translations") or {}), dict(neu)
    for feld in FELDER:
        gespeichert = alt.get(feld) or ""
        eintrag = None
        if geaendert is None or feld in geaendert:
            eintrag = bilingual.changed(stand.get(feld), gespeichert, neu[feld], lang, user)
        if eintrag is None:
            ergebnis[feld] = gespeichert
        elif not neu[feld]:
            stand.pop(feld, None)
        else:
            stand[feld] = eintrag
            ergebnis[feld] = bilingual.stored_text(eintrag)
    return {**ergebnis, "translations": stand}


def in_sprache(ref: dict, translations: dict, lang: str) -> dict:
    """Referenz mit den Texten in der Sprache ``lang`` und dem Stand der Übersetzung je Feld."""
    texte = {feld: bilingual.shown_text(e, ref[feld], lang) for feld, e in translations.items()}
    return {**ref, **texte, "uebersetzung": {feld: bilingual.summary(e) for feld, e in translations.items()}}


async def protokoll(ref_id: str) -> list[dict]:
    """Alle Übersetzungen einer Referenz, neueste zuerst."""
    cursor = database.translation_log.find({"refId": ref_id}, {"_id": 0, "refId": 0}).sort("_id", DESCENDING)
    return [doc async for doc in cursor]


# ---------------------------------------------------------------- Hintergrundlauf


async def _pending() -> list[tuple[str, dict]]:
    offen = []
    async for doc in database.references.find({}, {**dict.fromkeys(FELDER, 1), "translations": 1}):
        stand = doc.get("translations") or {}
        for feld in FELDER:
            if not doc.get(feld):
                continue
            if feld not in stand:   # aus der Zeit vor dieser Funktion, übernommen oder Dummy-Daten: zählt als deutsch
                eintrag = bilingual.adopted(doc[feld])
                gespeichert = await database.references.update_one(
                    {"_id": doc["_id"], feld: doc[feld], f"translations.{feld}": {"$exists": False}},
                    {"$set": {f"translations.{feld}": eintrag}},
                )
                if gespeichert.modified_count:
                    stand[feld] = eintrag
            if stand.get(feld, {}).get("state") == bilingual.PENDING:
                offen.append((f"project_references/{doc['_id']}/{feld}", stand[feld]))
    return sorted(offen, key=lambda item: item[1]["at"])


async def _finish(place: str, eintrag: dict) -> bool:
    _, ref_id, feld = place.split("/")
    gespeichert = await database.references.update_one(
        {"_id": ref_id, f"translations.{feld}.hash": eintrag["hash"]},   # inzwischen geändert oder gelöscht: nichts tun
        {"$set": {feld: bilingual.stored_text(eintrag), f"translations.{feld}": eintrag}},
    )
    if not gespeichert.matched_count:
        return False
    await database.translation_log.insert_one({"refId": ref_id, "feld": feld, **{key: eintrag[key] for key in _LOG_FELDER}})
    return True


async def _ask(prompt: str) -> str | None:
    settings = llm_settings.current()
    try:
        return await llm.ask_plain(settings, prompt, name="uebersetzung-eingabe", timeout=llm_settings.patient_timeout(settings))
    except HTTPException:
        return None


class Speicher:
    """Verbindet den Hintergrundlauf (eigener Thread) mit der Ereignisschleife, in der die Datenbank läuft."""

    loop: asyncio.AbstractEventLoop | None = None

    def run(self, coroutine: Coroutine):
        return asyncio.run_coroutine_threadsafe(coroutine, self.loop).result()

    def pending(self) -> list[tuple[str, dict]]:
        return self.run(_pending())

    def finish(self, place: str, eintrag: dict) -> bool:
        return self.run(_finish(place, eintrag))


speicher = Speicher()
arbeiter = bilingual.Worker(speicher, lambda prompt: speicher.run(_ask(prompt)), lambda: llm_settings.current().model)


def start() -> None:
    speicher.loop = asyncio.get_running_loop()
    arbeiter.start()

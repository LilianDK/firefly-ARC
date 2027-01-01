"""Einmalige Übernahme der Referenzen aus der früheren eigenständigen hornet-Anwendung.

Solange HORNET_URL gesetzt und die Übernahme nicht erledigt ist, fragt der Service jede Minute dort nach.
Kennungen, Nummern und Zeiten bleiben gleich, damit vorhandene Verknüpfungen in den Profilen weiter
stimmen. In der alten Anwendung wird nichts geändert. Danach wird sie nicht mehr gebraucht.
"""

import asyncio
import logging

import httpx
from pymongo.errors import PyMongoError

from .. import config
from ..db import database
from ..profiles import now_utc
from . import begriffe, store, uebersetzung
from .models import Referenz, ReferenzIn

log = logging.getLogger("profile-service")

RETRY_SECONDS = 60
MARKER = "takeover"


async def pending() -> bool:
    return bool(config.HORNET_URL) and await database.counters.find_one({"_id": MARKER}) is None


async def _fetch() -> list[tuple[Referenz, dict]]:
    """Referenzen und ihre Werte, wie sie gespeichert werden."""
    async with httpx.AsyncClient(timeout=config.HORNET_TIMEOUT, verify=config.HORNET_VERIFY_TLS) as client:
        resp = await client.get(f"{config.HORNET_URL}/api/referenzen")
    resp.raise_for_status()
    body = resp.json()
    if not isinstance(body, list):
        raise ValueError("Liste erwartet")
    # Erst alles prüfen, dann schreiben: entweder kommen alle Referenzen mit oder keine
    listen = await begriffe.laden()
    refs = [Referenz.model_validate(ref) for ref in body]
    return [(ref, listen.einsetzen(ref.model_dump(include=set(ReferenzIn.model_fields)))) for ref in refs]


async def take_over() -> int:
    """Übernimmt alle Referenzen, die es hier noch nicht gibt, und merkt sich, dass das erledigt ist."""
    refs = await _fetch()
    for ref, _werte in refs:
        await store.reserve_refnr(ref.refnr)
    added = 0
    for ref, werte in refs:
        refnr = ref.refnr or await store.next_refnr()
        # Inzwischen hier angelegte Referenz mit derselben Nummer: sie bekommt eine neue, die alte Nummer ist bekannt
        clash = await database.references.find_one({"refnr": refnr, "_id": {"$ne": ref.id}})
        if clash:
            await database.references.update_one({"_id": clash["_id"]}, {"$set": {"refnr": await store.next_refnr()}})
        doc = {"refnr": refnr, **werte,
               "createdAt": store.parse_time(ref.createdAt), "updatedAt": store.parse_time(ref.updatedAt)}
        result = await database.references.update_one({"_id": ref.id}, {"$setOnInsert": doc}, upsert=True)
        added += result.upserted_id is not None
    uebersetzung.arbeiter.wake()
    await database.counters.update_one({"_id": MARKER}, {"$set": {"at": now_utc(), "count": added}}, upsert=True)
    return added


async def run() -> None:
    """Läuft im Hintergrund, bis die Übernahme geklappt hat."""
    reported = ""
    while True:
        try:
            if await pending():
                log.info("%s Projektreferenzen aus dem bisherigen hornet übernommen", await take_over())
            return
        except (httpx.HTTPError, httpx.InvalidURL, ValueError, PyMongoError) as exc:
            # Denselben Grund nicht jede Minute wiederholen
            if type(exc).__name__ != reported:
                reported = type(exc).__name__
                log.warning("Übernahme aus dem bisherigen hornet (%s) steht noch aus: %s: %s", config.HORNET_URL, reported, exc)
        await asyncio.sleep(RETRY_SECONDS)

"""Projektreferenzen in MongoDB. Die Kennung (_id) ist ein kurzer String, sie steht in den verknüpften Profilen."""

import re
import uuid
from datetime import datetime, timezone

from pymongo import ReturnDocument

from ..db import database
from ..profiles import now_utc
from . import begriffe, uebersetzung
from .models import ReferenzIn

REF_PREFIX = "hornet-arc-"  # lesbare IDs: hornet-arc-0001, hornet-arc-0002, ...
COUNTER = "refnr"
ABTEILUNGEN = "abteilungen"   # Dokument in reference_settings mit den in der Datenpflege angelegten Kürzeln

# Felder, in denen die Stichwortsuche sucht
SEARCH_FIELDS = ("refnr", "name", "kunde", "von", "bis", "beschreibung", "situation", "herausforderungen",
                 "loesung", "sonstiges", "abteilung", "kritis", "themen")


# Steht nur noch in älteren Dokumenten: Den Link zum SharePoint gibt es im Formular nicht mehr
ENTFALLEN = ("sharepoint",)


def out(doc: dict, lang: str = "de") -> dict:
    """Dokument aus MongoDB so, wie es die API ausgibt, mit den Texten in der Sprache ``lang``."""
    times = {key: doc[key].isoformat() for key in ("createdAt", "updatedAt")}
    ref = {"id": doc["_id"], **{k: v for k, v in doc.items() if k not in ("_id", "translations", *ENTFALLEN)}, **times}
    return uebersetzung.in_sprache(ref, doc.get("translations") or {}, lang)


def parse_time(value: object) -> datetime:
    """Zeitangabe aus einem Export; fehlt sie oder ist sie unlesbar, gilt jetzt."""
    try:
        parsed = datetime.fromisoformat(value) if isinstance(value, str) else now_utc()
    except ValueError:
        return now_utc()
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


async def next_refnr() -> str:
    """Nächste freie Nummer. Nummern werden nie wiederverwendet, auch nach dem Löschen."""
    counter = await database.counters.find_one_and_update(
        {"_id": COUNTER}, {"$inc": {"last": 1}}, upsert=True, return_document=ReturnDocument.AFTER
    )
    return f"{REF_PREFIX}{counter['last']:04d}"


async def reserve_refnr(refnr: str) -> None:
    """Sorgt dafür, dass neue Nummern erst nach ``refnr`` beginnen."""
    number = refnr.removeprefix(REF_PREFIX)
    if number.isdecimal():
        await database.counters.update_one({"_id": COUNTER}, {"$max": {"last": int(number)}}, upsert=True)


async def find(q: str = "", einheit: str | None = None, limit: int = 0, lang: str = "de") -> list[dict]:
    """Referenzen, neueste zuerst. ``q``: Stichworte, die alle vorkommen müssen; ``einheit``: nur mit PT bzw. EUR."""
    cursor = database.references.find(_filter(q, einheit)).sort([("von", -1), ("refnr", 1)]).limit(limit)
    return [out(doc, lang) async for doc in cursor]


async def count(q: str = "") -> int:
    return await database.references.count_documents(_filter(q))


def _filter(q: str, einheit: str | None = None) -> dict:
    conditions: list[dict] = [
        {"$or": [{field: {"$regex": re.escape(term), "$options": "i"}} for field in SEARCH_FIELDS]} for term in q.split()
    ]
    if einheit:
        conditions.append({f"volumen{einheit}": {"$ne": None}})
    return {"$and": conditions} if conditions else {}


async def by_ids(ids: list[str]) -> list[dict]:
    return [out(doc) async for doc in database.references.find({"_id": {"$in": ids}})]


async def get(ref_id: str, lang: str = "de") -> dict | None:
    doc = await database.references.find_one({"_id": ref_id})
    return out(doc, lang) if doc else None


async def insert(data: ReferenzIn, created: datetime | None = None, lang: str = "de", user: str = "") -> dict:
    now = now_utc()
    werte = (await begriffe.laden()).einsetzen(data.model_dump())
    doc = {"_id": uuid.uuid4().hex[:12], "refnr": await next_refnr(),
           **uebersetzung.eingabe({}, werte, lang, user),
           "createdAt": created or now, "updatedAt": now}
    await database.references.insert_one(doc)
    uebersetzung.arbeiter.wake()
    return out(doc, lang)


async def update(ref_id: str, data: ReferenzIn, lang: str = "de", user: str = "") -> dict | None:
    """Überschreibt eine Referenz, die Texte kommen in der Sprache ``lang``. None, wenn es die Kennung nicht gibt."""
    while old := await database.references.find_one({"_id": ref_id}):
        werte = (await begriffe.laden()).einsetzen(data.model_dump(), old)
        new = uebersetzung.eingabe(old, werte, lang, user, data.geaendert)
        # Wird inzwischen eine Übersetzung fertig, passt „translations“ nicht mehr: mit dem neuen Stand noch einmal
        doc = await database.references.find_one_and_update(
            {"_id": ref_id, "translations": old.get("translations")}, {"$set": {**new, "updatedAt": now_utc()}},
            return_document=ReturnDocument.AFTER,
        )
        if doc:
            uebersetzung.arbeiter.wake()
            return out(doc, lang)
    return None


async def delete(ref_id: str) -> bool:
    await database.translation_log.delete_many({"refId": ref_id})
    return (await database.references.delete_one({"_id": ref_id})).deleted_count > 0


async def count_abteilungen() -> list[dict]:
    """Alle verwendeten oder angelegten Abteilungskürzel mit der Zahl der Referenzen."""
    angelegt = await database.reference_settings.find_one({"_id": ABTEILUNGEN}) or {}
    anzahl = dict.fromkeys(angelegt.get("kuerzel", []), 0)
    async for row in await database.references.aggregate([{"$group": {"_id": "$abteilung", "anzahl": {"$sum": 1}}}]):
        anzahl[row["_id"]] = row["anzahl"]
    return [{"kuerzel": k, "anzahl": anzahl[k]} for k in sorted(anzahl, key=lambda k: ((k or "").casefold(), k or ""))]


async def add_abteilung(kuerzel: str) -> bool:
    """Legt ein Kürzel an, das noch keine Referenz verwendet. False, wenn es das schon gibt, auch in anderer Schreibweise."""
    if kuerzel.casefold() in ((a["kuerzel"] or "").casefold() for a in await count_abteilungen()):
        return False
    await database.reference_settings.update_one({"_id": ABTEILUNGEN}, {"$addToSet": {"kuerzel": kuerzel}}, upsert=True)
    return True


async def delete_abteilung(kuerzel: str) -> bool:
    """Löscht ein angelegtes Kürzel. False, wenn es noch in Referenzen steht."""
    if await database.references.count_documents({"abteilung": kuerzel}, limit=1):
        return False
    await database.reference_settings.update_one({"_id": ABTEILUNGEN}, {"$pull": {"kuerzel": kuerzel}})
    return True


async def rename_abteilung(alt: str, neu: str) -> int:
    """Benennt ein Kürzel überall um und gibt zurück, in wie vielen Referenzen es stand."""
    result = await database.references.update_many({"abteilung": alt}, {"$set": {"abteilung": neu, "updatedAt": now_utc()}})
    if alt != neu:
        # Erst ergänzen, dann entfernen: in einem Schritt erlaubt MongoDB das für dasselbe Feld nicht
        angelegt = await database.reference_settings.update_one({"_id": ABTEILUNGEN, "kuerzel": alt}, {"$addToSet": {"kuerzel": neu}})
        if angelegt.matched_count:
            await database.reference_settings.update_one({"_id": ABTEILUNGEN}, {"$pull": {"kuerzel": alt}})
    return result.matched_count

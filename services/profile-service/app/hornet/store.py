"""Projektreferenzen in MongoDB. Die Kennung (_id) ist ein kurzer String, sie steht in den verknüpften Profilen."""

import re
import uuid
from datetime import datetime, timezone

from pymongo import ReturnDocument

from ..db import database
from ..profiles import now_utc
from .models import ReferenzIn

REF_PREFIX = "hornet-arc-"  # lesbare IDs: hornet-arc-0001, hornet-arc-0002, ...
COUNTER = "refnr"

# Felder, in denen die Stichwortsuche sucht
SEARCH_FIELDS = ("refnr", "name", "kunde", "von", "bis", "beschreibung", "situation", "herausforderungen",
                 "loesung", "sonstiges", "abteilung", "kritis", "themen")


def out(doc: dict) -> dict:
    """Dokument aus MongoDB so, wie es die API ausgibt."""
    times = {key: doc[key].isoformat() for key in ("createdAt", "updatedAt")}
    return {"id": doc["_id"], **{k: v for k, v in doc.items() if k != "_id"}, **times}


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


async def find(q: str = "", einheit: str | None = None, limit: int = 0) -> list[dict]:
    """Referenzen, neueste zuerst. ``q``: Stichworte, die alle vorkommen müssen; ``einheit``: nur mit PT bzw. EUR."""
    cursor = database.references.find(_filter(q, einheit)).sort([("von", -1), ("refnr", 1)]).limit(limit)
    return [out(doc) async for doc in cursor]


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


async def get(ref_id: str) -> dict | None:
    doc = await database.references.find_one({"_id": ref_id})
    return out(doc) if doc else None


async def insert(data: ReferenzIn, created: datetime | None = None) -> dict:
    now = now_utc()
    doc = {"_id": uuid.uuid4().hex[:12], "refnr": await next_refnr(), **data.model_dump(),
           "createdAt": created or now, "updatedAt": now}
    await database.references.insert_one(doc)
    return out(doc)


async def update(ref_id: str, data: ReferenzIn) -> dict | None:
    """Überschreibt eine Referenz. None, wenn es die Kennung nicht gibt."""
    doc = await database.references.find_one_and_update(
        {"_id": ref_id}, {"$set": {**data.model_dump(), "updatedAt": now_utc()}}, return_document=ReturnDocument.AFTER
    )
    return out(doc) if doc else None


async def delete(ref_id: str) -> bool:
    return (await database.references.delete_one({"_id": ref_id})).deleted_count > 0


async def count_abteilungen() -> list[dict]:
    """Alle verwendeten Abteilungskürzel mit der Zahl der Referenzen."""
    rows = await database.references.aggregate([
        {"$group": {"_id": "$abteilung", "anzahl": {"$sum": 1}}}, {"$sort": {"_id": 1}},
    ])
    return [{"kuerzel": row["_id"], "anzahl": row["anzahl"]} async for row in rows]


async def rename_abteilung(alt: str, neu: str) -> int:
    """Benennt ein Kürzel in allen Referenzen um und gibt zurück, wie viele es waren."""
    result = await database.references.update_many({"abteilung": alt}, {"$set": {"abteilung": neu, "updatedAt": now_utc()}})
    return result.matched_count

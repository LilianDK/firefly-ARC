"""Mehrere benannte Versionen des eigenen Profils, z. B. je Angebot oder Zielgruppe.

Die Version ``standard`` ist das Profil aus ``/api/me`` (Sammlung ``profiles``). Weitere
Versionen liegen als eigenständige Kopien in ``profile_versions``. So bleiben vorhandene
Profile ohne Migration gültig, auch wenn man auf einen älteren Stand zurückgeht.

Zu jeder weiteren Version gehört die Pflichtangabe ``difference``: Was macht sie anders?
"""

from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Body, Depends, HTTPException
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from .auth import current_user
from .db import database
from .profiles import clean, now_utc, out

STANDARD = "standard"
STANDARD_NAME = "Standard"
MAX_NAME = 80
MAX_DIFFERENCE = 300
MAX_VERSIONS = 50

router = APIRouter(prefix="/api/me/versions")


def _text(body: Any, key: str) -> str:
    value = body.get(key) if isinstance(body, dict) else None
    return " ".join(value.split()) if isinstance(value, str) else ""


def _details(body: Any, difference_required: bool = True) -> dict:
    """Name und Unterschied prüfen: {name, difference}."""
    name, difference = _text(body, "name"), _text(body, "difference")
    if not name:
        raise HTTPException(400, "Bitte einen Namen für die Version angeben")
    if len(name) > MAX_NAME:
        raise HTTPException(400, f"Der Name darf höchstens {MAX_NAME} Zeichen haben")
    if difference_required and not difference:
        raise HTTPException(400, "Bitte angeben, was diese Version anders macht")
    if len(difference) > MAX_DIFFERENCE:
        raise HTTPException(400, f"Die Angabe zum Unterschied darf höchstens {MAX_DIFFERENCE} Zeichen haben")
    return {"name": name, "difference": difference}


def _object_id(version_id: str) -> ObjectId:
    try:
        return ObjectId(version_id)
    except InvalidId:
        raise _missing() from None


def _missing() -> HTTPException:
    return HTTPException(404, "Diese Version gibt es nicht mehr")


def _taken() -> HTTPException:
    return HTTPException(409, "Eine Version mit diesem Namen gibt es schon")


def _head(doc: dict | None) -> dict:
    """Angaben ohne Inhalt. ``versionName`` steht nur am Standardprofil, und nur nach Umbenennen."""
    doc = doc or {}
    difference = doc.get("difference") or ""
    if "nameKey" not in doc:
        return {"id": STANDARD, "name": doc.get("versionName") or STANDARD_NAME, "difference": difference}
    return {"id": str(doc["_id"]), "name": doc["name"], "difference": difference}


def _full(doc: dict) -> dict:
    return {**_head(doc), **out(doc)}


async def _check_standard_name(user: str, name: str) -> None:
    standard = await database.profiles.find_one({"ownerId": user}, {"versionName": 1})
    if _head(standard)["name"].casefold() == name.casefold():
        raise _taken()


@router.get("")
async def list_versions(user: str = Depends(current_user)):
    """Alle Versionen ohne Inhalt, Standard zuerst: {versions: [{id, name, difference}]}."""
    standard = await database.profiles.find_one({"ownerId": user}, {"versionName": 1, "difference": 1})
    more = await database.versions.find({"ownerId": user}, {"name": 1, "nameKey": 1, "difference": 1}).sort("nameKey").to_list()
    return {"versions": [_head(standard), *map(_head, more)]}


@router.post("", status_code=201)
async def create_version(body: Any = Body(...), user: str = Depends(current_user)):
    """Neue Version anlegen: {name, difference, de, en}."""
    details = _details(body)
    name = details["name"]
    content = clean(body)
    await _check_standard_name(user, name)
    if await database.versions.count_documents({"ownerId": user}) >= MAX_VERSIONS - 1:
        raise HTTPException(409, f"Mehr als {MAX_VERSIONS} Versionen sind nicht möglich")
    now = now_utc()
    doc = {"ownerId": user, **details, "nameKey": name.casefold(), **content, "createdAt": now, "updatedAt": now}
    try:
        await database.versions.insert_one(doc)
    except DuplicateKeyError:
        raise _taken() from None
    return _full(doc)


@router.get("/{version_id}")
async def get_version(version_id: str, user: str = Depends(current_user)):
    if version_id == STANDARD:
        doc = await database.profiles.find_one({"ownerId": user})
    else:
        doc = await database.versions.find_one({"_id": _object_id(version_id), "ownerId": user})
    if doc is None:
        raise HTTPException(404, "Noch kein Profil gespeichert") if version_id == STANDARD else _missing()
    return _full(doc)


@router.put("/{version_id}")
async def save_version(version_id: str, body: Any = Body(...), user: str = Depends(current_user)):
    """Inhalt einer Version ersetzen (beide Sprachen). Nur ``standard`` wird dabei bei Bedarf angelegt."""
    now = now_utc()
    changes: dict = {"$set": {**clean(body), "updatedAt": now}}
    if version_id == STANDARD:
        changes["$setOnInsert"] = {"ownerId": user, "createdAt": now}
        doc = await database.profiles.find_one_and_update(
            {"ownerId": user}, changes, upsert=True, return_document=ReturnDocument.AFTER
        )
    else:
        doc = await database.versions.find_one_and_update(
            {"_id": _object_id(version_id), "ownerId": user}, changes, return_document=ReturnDocument.AFTER
        )
    if doc is None:
        raise _missing()
    return _full(doc)


@router.patch("/{version_id}")
async def edit_version(version_id: str, body: Any = Body(...), user: str = Depends(current_user)):
    """Name und Unterschied ändern: {name, difference}. Der Inhalt bleibt unberührt."""
    details = _details(body, difference_required=version_id != STANDARD)
    name, difference = details["name"], details["difference"]
    if version_id == STANDARD:
        if await database.versions.find_one({"ownerId": user, "nameKey": name.casefold()}, {"_id": 1}):
            raise _taken()
        doc = await database.profiles.find_one_and_update(
            {"ownerId": user},
            {"$set": {"versionName": name, "difference": difference}},
            return_document=ReturnDocument.AFTER,
        )
    else:
        oid = _object_id(version_id)
        await _check_standard_name(user, name)
        try:
            doc = await database.versions.find_one_and_update(
                {"_id": oid, "ownerId": user},
                {"$set": {**details, "nameKey": name.casefold()}},
                return_document=ReturnDocument.AFTER,
            )
        except DuplicateKeyError:
            raise _taken() from None
    if doc is None:
        raise _missing()
    return _head(doc)


@router.delete("/{version_id}", status_code=204)
async def delete_version(version_id: str, user: str = Depends(current_user)) -> None:
    if version_id == STANDARD:
        raise HTTPException(400, "Die Standardversion kann nicht gelöscht werden")
    result = await database.versions.delete_one({"_id": _object_id(version_id), "ownerId": user})
    if not result.deleted_count:
        raise _missing()

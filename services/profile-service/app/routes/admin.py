"""Wer ist angemeldet, und die Admin-Sicht auf alle Profile (nur lesend)."""

import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException

from .. import config
from ..auth import User, find_user, require_admin
from ..db import database
from ..profiles import LANGUAGES, out

log = logging.getLogger("profile-service")

router = APIRouter()

# Diese persönlichen Angaben braucht die Liste, je Sprachfassung
LIST_FIELDS = ("title", "firstName", "lastName", "jobTitle")


@router.get("/api/session")
async def session(user: User | None = Depends(find_user)):
    """Wer ist angemeldet? Antwortet auch ohne Anmeldung, dann mit user = null."""
    return {
        "user": user.name if user else None,
        "admin": bool(user and user.admin),
        "loginUrl": config.PORTAL_LOGIN_URL if config.PORTAL_URL else "",
    }


def _first_text(latest: dict, field: str) -> str:
    """Angabe aus der ersten Sprachfassung, die sie hat."""
    values = latest.get(field) or {}
    return next((v.strip() for lang in LANGUAGES if isinstance(v := values.get(lang), str) and v.strip()), "")


def _list_entry(row: dict) -> dict:
    latest = row["latest"]
    title, first_name, last_name, job_title = (_first_text(latest, field) for field in LIST_FIELDS)
    updated = latest.get("updatedAt")
    return {
        "ownerId": row["_id"],
        "name": " ".join(filter(None, (title, first_name, last_name))),
        "jobTitle": job_title,
        "updatedAt": updated.isoformat() if isinstance(updated, datetime) else None,
        "versions": row["versions"],
    }


@router.get("/api/admin/profiles")
async def list_profiles(_admin: User = Depends(require_admin)):
    """Alle Profile, eine Zeile je Person: die zuletzt gepflegte Version und wie viele es gibt."""
    # Erst verkleinern, dann sortieren: Fotos und Texte braucht die Liste nicht
    fields = {field: {lang: f"${lang}.personal.{field}" for lang in LANGUAGES} for field in LIST_FIELDS}
    slim = [
        {"$match": {"ownerId": {"$type": "string"}}},
        {"$project": {"ownerId": 1, "updatedAt": 1, **fields}},
    ]
    rows = await database.profiles.aggregate([
        *slim,
        {"$unionWith": {"coll": database.versions.name, "pipeline": slim}},
        {"$sort": {"updatedAt": -1, "_id": -1}},
        {"$group": {"_id": "$ownerId", "latest": {"$first": "$$ROOT"}, "versions": {"$sum": 1}}},
        {"$sort": {"latest.updatedAt": -1, "_id": 1}},
    ])
    return {"profiles": [_list_entry(row) async for row in rows]}


@router.get("/api/admin/profiles/{owner_id:path}")
async def read_profile(owner_id: str, admin: User = Depends(require_admin)):
    """Zuletzt gepflegte Version einer Person, nur lesend."""
    found = [
        await collection.find_one({"ownerId": owner_id}, sort=[("updatedAt", -1), ("_id", -1)])
        for collection in (database.profiles, database.versions)
    ]
    docs = [doc for doc in found if doc]
    if not docs:
        raise HTTPException(404, "Kein Profil gefunden")
    doc = max(docs, key=lambda d: d["updatedAt"])
    log.info("Admin %s liest das Profil von %s", admin.name, owner_id)
    return out(doc)

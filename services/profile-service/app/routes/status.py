"""Läuft der Service, und ist alles für den Import bereit?"""

import asyncio

import httpx
from fastapi import APIRouter, Depends

from .. import config, llm_settings
from ..auth import current_user
from ..db import database

router = APIRouter()


@router.get("/api/health")
async def health():
    await database.db.command("ping")
    return {"ok": True}


async def _extractor_ok() -> bool:
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            return (await client.get(f"{config.EXTRACTOR_URL}/health")).status_code < 400
    except httpx.HTTPError:
        return False


@router.get("/api/status")
async def status(_user: str = Depends(current_user)):
    """Bereitschaft für den Import: Text-Extraktor und Sprachmodell erreichbar?"""
    settings = llm_settings.current()
    extractor_ok, llm = await asyncio.gather(_extractor_ok(), llm_settings.check(settings))
    return {"extractor": extractor_ok, "llm": {**llm, "model": settings.model}, "ok": extractor_ok and llm["ok"]}

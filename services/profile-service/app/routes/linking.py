"""Projekte aus hornet suchen und verknüpfte Projekte abgleichen."""

from typing import Any

from fastapi import APIRouter, Body, Depends, Query

from ..auth import current_user
from ..hornet import linking

router = APIRouter()


@router.get("/api/hornet/projects")
async def search_hornet_projects(q: str = Query("", max_length=200), _user: str = Depends(current_user)):
    """Projekte in hornet suchen: {projects: [...], total}. Speichert nichts."""
    return await linking.search(q)


@router.post("/api/hornet/projects/lookup")
async def lookup_hornet_projects(body: Any = Body(...), _user: str = Depends(current_user)):
    """Aktueller Stand verknüpfter Projekte: {ids: [...]} -> {projects: [...], missing: [...]}."""
    return await linking.lookup(body.get("ids") if isinstance(body, dict) else None)

"""Bezeichnungen und Auswahllisten der Projektreferenzen: lesen dürfen alle Angemeldeten, ändern nur Admins."""

import logging

from fastapi import APIRouter, Depends, HTTPException

from ..auth import User, current_user, require_admin
from ..hornet import begriffe

log = logging.getLogger("profile-service")

router = APIRouter()

CHANGED_MEANWHILE = HTTPException(409, "Inzwischen hat jemand anderes gespeichert. Bitte neu laden.")


@router.get("/api/begriffe")
async def read_terms(_user: str = Depends(current_user)):
    """Aktuelle Bezeichnungen und Auswahllisten in beiden Sprachen."""
    return (await begriffe.laden()).out()


@router.get("/api/admin/begriffe")
async def read_terms_for_admins(_admin: User = Depends(require_admin)):
    """Dazu: Stand, ausgelieferte Bezeichnungen und wie oft ein Listeneintrag verwendet wird."""
    return await begriffe.fuer_admins()


@router.put("/api/admin/begriffe/bezeichnungen")
async def save_labels(data: begriffe.BezeichnungenIn, admin: User = Depends(require_admin)):
    try:
        await begriffe.bezeichnungen_speichern(data, admin.name)
    except begriffe.VeralteterStand as exc:
        raise CHANGED_MEANWHILE from exc
    log.info("Admin %s ändert die Bezeichnungen der Projektreferenzen", admin.name)
    return await begriffe.fuer_admins()


@router.put("/api/admin/begriffe/{liste}")
async def save_list(liste: begriffe.Liste, data: begriffe.ListeIn, admin: User = Depends(require_admin)):
    """Auswahlliste speichern. Umbenannte Einträge werden in allen Referenzen umgestellt."""
    try:
        await begriffe.liste_speichern(liste, data, admin.name)
    except begriffe.VeralteterStand as exc:
        raise CHANGED_MEANWHILE from exc
    log.info("Admin %s ändert die Auswahlliste „%s“ der Projektreferenzen", admin.name, liste)
    return await begriffe.fuer_admins()

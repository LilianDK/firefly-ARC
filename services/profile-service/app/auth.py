"""Wer ist angemeldet, und mit welchen Rechten?

Mit PORTAL_URL: Der Browser schickt das Sitzungs-Cookie des App-Portals mit (gleiche Domain).
Der Service fragt damit das Portal nach Name und Rolle. Die Kennung lässt sich so nicht im
Browser fälschen, der Header X-User-Id wird ignoriert. Rolle ``admin`` = darf alle Profile lesen.

Ohne PORTAL_URL (lokal): Header oder DEFAULT_USER_ID, ungeprüft. Deshalb gibt es dort keine Admins.
"""

import re
import time
from typing import NamedTuple

import httpx
from fastapi import Depends, HTTPException, Request

from . import config

COOKIE = "portal_session"
CACHE_SECONDS = 30  # nicht für jede Korrektur beim Tippen das Portal fragen
_TOKEN = re.compile(r"[A-Za-z0-9_.-]{1,2000}")


class User(NamedTuple):
    name: str  # Anmeldename aus dem Portal
    admin: bool = False  # hat im Portal Admin-Rechte


_cache: dict[str, tuple[float, User]] = {}


def _token(request: Request) -> str | None:
    # Wie im Portal selbst zerlegen: Cookies anderer Apps auf derselben Domain dürfen nicht stören
    for part in request.headers.get("cookie", "").split(";"):
        name, _, value = part.strip().partition("=")
        if name == COOKIE and value:
            value = value.strip('"')
            return value if _TOKEN.fullmatch(value) else None
    return None


async def _ask_portal(token: str) -> User | None:
    """Name und Rolle zur Sitzung, None wenn sie ungültig oder abgelaufen ist."""
    unavailable = HTTPException(503, "Die Anmeldung kann gerade nicht geprüft werden, das App-Portal antwortet nicht.")
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            res = await client.get(f"{config.PORTAL_URL}/api/me", headers={"Cookie": f"{COOKIE}={token}"})
        if res.status_code == 401:
            return None
        res.raise_for_status()
        data = res.json()
        name, role = data["name"], data["role"]
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, TypeError) as exc:
        raise unavailable from exc
    if not isinstance(name, str) or not name.strip():
        raise unavailable
    return User(name.strip(), role == "admin")


async def find_user(request: Request) -> User | None:
    if not config.PORTAL_URL:
        name = (request.headers.get(config.USER_HEADER) or config.DEFAULT_USER_ID or "").strip()
        return User(name) if name else None

    token = _token(request)
    if not token:
        return None
    now = time.monotonic()
    hit = _cache.get(token)
    if hit and hit[0] > now:
        return hit[1]
    user = await _ask_portal(token)
    for key in [k for k, (expires, _) in _cache.items() if expires <= now]:
        _cache.pop(key, None)
    if user:
        _cache[token] = (now + CACHE_SECONDS, user)
    return user


async def signed_in(user: User | None = Depends(find_user)) -> User:
    if user is None:
        raise HTTPException(401, "Nicht angemeldet")
    if len(user.name) > 200:
        raise HTTPException(400, "Ungültige Benutzerkennung")
    return user


async def current_user(user: User = Depends(signed_in)) -> str:
    """Kennung des angemeldeten Mitarbeiters. Jeder Zugriff auf Profile filtert danach."""
    return user.name


async def require_admin(user: User = Depends(signed_in)) -> User:
    if not user.admin:
        raise HTTPException(403, "Nur für Admins")
    return user

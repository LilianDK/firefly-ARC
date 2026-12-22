"""Anmeldung über das App-Portal und Admin-Sicht. Das Portal ist nachgebaut, MongoDB ist echt."""

from datetime import datetime, timedelta, timezone

import httpx
import pytest

from app import auth, config
from app.db import database

from .test_api import client  # noqa: F401

SESSIONS = {"tok-anna": ("anna", "user"), "tok-ben": ("ben", "user"), "tok-chefin": ("chefin", "admin")}


@pytest.fixture()
def portal(monkeypatch):
    """Portal mit GET /api/me wie im echten server.py. calls = Anfragen, down = nicht erreichbar."""
    state = {"calls": [], "down": False}

    def handler(request: httpx.Request) -> httpx.Response:
        state["calls"].append(request)
        if state["down"]:
            raise httpx.ConnectError("weg")
        session = SESSIONS.get(request.headers["cookie"].removeprefix("portal_session="))
        if request.url.path != "/api/me" or not session:
            return httpx.Response(401, text="Nicht angemeldet\n")
        return httpx.Response(200, json={"name": session[0], "role": session[1]})

    real = httpx.AsyncClient
    monkeypatch.setattr(auth.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(config, "PORTAL_URL", "http://portal")
    auth._cache.clear()
    yield state
    auth._cache.clear()


def as_user(name: str, **extra) -> dict:
    return {"Cookie": f"andere=x y; portal_session=tok-{name}", **extra}


def person(first: str, job: str = "") -> dict:
    return {"de": {"personal": {"firstName": first, "lastName": "Test", "jobTitle": job}}}


@pytest.fixture()
def versions(client):  # noqa: F811
    async def wipe():
        await database.versions.delete_many({})

    async def add(docs):
        await database.versions.insert_many(docs)

    client.portal.call(wipe)
    yield lambda docs: client.portal.call(add, docs)
    client.portal.call(wipe)


def test_kennung_kommt_nur_aus_dem_portal(client, portal):  # noqa: F811
    assert client.put("/api/me", json=person("Anna"), headers=as_user("anna")).json()["ownerId"] == "anna"
    # Eine im Browser gewählte Kennung zählt nicht
    forged = client.put("/api/me", json=person("Ben"), headers=as_user("ben", **{"X-User-Id": "anna"}))
    assert forged.json()["ownerId"] == "ben"
    assert client.get("/api/me", headers=as_user("anna")).json()["de"]["personal"]["firstName"] == "Anna"


@pytest.mark.parametrize("headers", [{}, {"X-User-Id": "anna"}, {"Cookie": "portal_session=falsch"}, {"Cookie": 'portal_session="a b"'}])
def test_ohne_gueltige_anmeldung_kein_zugriff(client, portal, headers):  # noqa: F811
    assert client.get("/api/me", headers=headers).status_code == 401
    assert client.put("/api/me", json=person("X"), headers=headers).status_code == 401
    assert client.get("/api/me/versions", headers=headers).status_code == 401
    assert client.get("/api/admin/profiles", headers=headers).status_code == 401
    assert client.get("/api/session", headers=headers).json() == {"user": None, "admin": False, "loginUrl": "/login"}


def test_fremde_versionen_bleiben_verborgen(client, portal, versions):  # noqa: F811
    client.put("/api/me", json=person("Anna"), headers=as_user("anna"))
    body = {"name": "Bank", "difference": "Kurz", **person("Anna")}
    path = "/api/me/versions/" + client.post("/api/me/versions", json=body, headers=as_user("anna")).json()["id"]
    assert client.get(path, headers=as_user("anna")).status_code == 200
    # Weder andere Testuser noch Admins kommen über die Versions-ID heran, auch nicht mit fremder Kennung im Header
    for name in ("ben", "chefin"):
        headers = as_user(name, **{"X-User-Id": "anna"})
        assert client.get(path, headers=headers).status_code == 404
        assert client.put(path, json=person("X"), headers=headers).status_code == 404
        assert client.patch(path, json={"name": "X", "difference": "X"}, headers=headers).status_code == 404
        assert client.delete(path, headers=headers).status_code == 404
    assert client.get("/api/admin/profiles", headers=as_user("chefin")).json()["profiles"][0]["versions"] == 2


def test_portal_nicht_erreichbar(client, portal):  # noqa: F811
    portal["down"] = True
    assert client.get("/api/me", headers=as_user("anna")).status_code == 503


def test_portal_wird_nicht_bei_jeder_anfrage_gefragt(client, portal):  # noqa: F811
    for _ in range(3):
        client.get("/api/me", headers=as_user("anna"))
    assert len(portal["calls"]) == 1
    # Nur das eigene Cookie geht an das Portal
    assert portal["calls"][0].headers["cookie"] == "portal_session=tok-anna"


def test_admin_sicht_nur_fuer_admins(client, portal):  # noqa: F811
    client.put("/api/me", json=person("Anna"), headers=as_user("anna"))
    for path in ("/api/admin/profiles", "/api/admin/profiles/anna"):
        assert client.get(path, headers=as_user("ben")).status_code == 403
        assert client.get(path, headers=as_user("chefin")).status_code == 200
    # Nur lesen
    assert client.put("/api/admin/profiles/anna", json=person("X"), headers=as_user("chefin")).status_code == 405
    assert client.get("/api/admin/profiles/niemand", headers=as_user("chefin")).status_code == 404
    assert client.get("/api/session", headers=as_user("chefin")).json()["admin"] is True
    assert client.get("/api/session", headers=as_user("ben")).json()["admin"] is False


def test_ohne_portal_gibt_es_keine_admins(client):  # noqa: F811
    assert client.get("/api/admin/profiles", headers={"X-User-Id": "chefin"}).status_code == 403
    assert client.get("/api/session").json() == {"user": config.DEFAULT_USER_ID, "admin": False, "loginUrl": ""}


def test_liste_zeigt_je_person_die_neueste_version(client, portal, versions):  # noqa: F811
    client.put("/api/me", json=person("Anna", "Alt"), headers=as_user("anna"))
    client.put("/api/me", json=person("Ben", "Berater"), headers=as_user("ben"))
    now = datetime.now(timezone.utc)
    versions([
        {"ownerId": "anna", "name": "Neu", "nameKey": "neu", **person("Anna", "Neu"), "updatedAt": now + timedelta(hours=1)},
        {"ownerId": "ben", "name": "Alt", "nameKey": "alt", **person("Ben", "Früher"), "updatedAt": now - timedelta(days=1)},
        # Nur eine Zusatzversion, kein Standardprofil; Name nur in der englischen Fassung
        {"ownerId": "a/b", "name": "X", "nameKey": "x", "en": person("Carla", "Lead")["de"], "updatedAt": now - timedelta(days=2)},
    ])
    rows = client.get("/api/admin/profiles", headers=as_user("chefin")).json()["profiles"]
    assert [(r["ownerId"], r["name"], r["jobTitle"], r["versions"]) for r in rows] == [
        ("anna", "Anna Test", "Neu", 2),
        ("ben", "Ben Test", "Berater", 2),
        ("a/b", "Carla Test", "Lead", 1),
    ]
    assert datetime.fromisoformat(rows[0]["updatedAt"]) > now

    def job(owner: str) -> str:
        doc = client.get(f"/api/admin/profiles/{owner}", headers=as_user("chefin")).json()
        return (doc["de"] or doc["en"])["personal"]["jobTitle"]

    assert (job("anna"), job("ben"), job("a%2Fb")) == ("Neu", "Berater", "Lead")

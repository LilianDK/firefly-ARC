"""API-Tests gegen eine echte MongoDB (MONGODB_URI, Standard: localhost:27017)."""

import os

import pytest
from fastapi.testclient import TestClient

os.environ["MONGODB_DB"] = "firefly_arc_test"

from app import config  # noqa: E402
from app.main import app  # noqa: E402

config.MONGODB_DB = "firefly_arc_test"


async def _wipe():
    from app.db import database

    await database.profiles.delete_many({})


@pytest.fixture()
def client():
    with TestClient(app) as c:
        c.portal.call(_wipe)
        yield c
        c.portal.call(_wipe)


PROFILE = {
    "de": {
        "personal": {"title": "Dr.", "firstName": "Erika", "lastName": "Mustermann", "jobTitle": "Datenwissenschaftlerin"},
        "work": [{"position": "Analystin", "employer": "ACME", "from": "2020-01", "current": True}],
        "digitalSkills": {"text": "Python, MongoDB"},
    },
    "en": {
        "personal": {"title": "Dr.", "firstName": "Erika", "lastName": "Mustermann", "jobTitle": "Data Scientist"},
    },
}


def test_eigenes_profil_anlegen_und_aendern(client):
    assert client.get("/api/me").status_code == 404

    r = client.put("/api/me", json=PROFILE)
    assert r.status_code == 200
    created = r.json()
    assert created["ownerId"] == config.DEFAULT_USER_ID
    assert created["en"]["personal"]["jobTitle"] == "Data Scientist"

    changed = {**PROFILE, "de": {**PROFILE["de"], "personal": {**PROFILE["de"]["personal"], "lastName": "Musterfrau"}}}
    updated = client.put("/api/me", json=changed).json()
    assert updated["de"]["personal"]["lastName"] == "Musterfrau"
    assert updated["createdAt"] == created["createdAt"]

    loaded = client.get("/api/me").json()
    assert loaded["de"]["personal"]["lastName"] == "Musterfrau"
    assert loaded["de"]["work"][0]["employer"] == "ACME"


def test_jeder_sieht_nur_sein_profil(client):
    client.put("/api/me", json=PROFILE, headers={"X-User-Id": "anna"})
    other = {"de": {"personal": {"firstName": "Ben"}}}
    client.put("/api/me", json=other, headers={"X-User-Id": "ben"})

    assert client.get("/api/me", headers={"X-User-Id": "anna"}).json()["de"]["personal"]["firstName"] == "Erika"
    assert client.get("/api/me", headers={"X-User-Id": "ben"}).json()["de"]["personal"]["firstName"] == "Ben"
    assert client.get("/api/me", headers={"X-User-Id": "carla"}).status_code == 404
    # Die alte Profilliste gibt es nicht mehr
    assert client.get("/api/profiles").status_code in (404, 405)


def test_ohne_login_und_ohne_standardnutzer(client, monkeypatch):
    monkeypatch.setattr(config, "DEFAULT_USER_ID", "")
    assert client.get("/api/me").status_code == 401


def test_validierung(client):
    assert client.put("/api/me", json={"de": {"personal": {}}}).status_code == 400
    assert client.put("/api/me", json={"de": {"personal": {"firstName": "A"}, "$where": "1"}}).status_code == 400
    assert client.put("/api/me", json={"de": {"personal": {"firstName": "A"}, "x": {"a.b": 1}}}).status_code == 400
    assert client.put("/api/me", json={"de": "kaputt"}).status_code == 400
    assert client.put("/api/me", json=[1, 2]).status_code == 400
    # Name nur in der englischen Fassung reicht
    assert client.put("/api/me", json={"en": {"personal": {"lastName": "Doe"}}}).status_code == 200


def test_health(client):
    assert client.get("/api/health").json() == {"ok": True}

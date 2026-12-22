"""Mehrere Profilversionen: gegen eine echte MongoDB wie test_api.py."""

import pytest

from .test_api import PROFILE, client as _client  # noqa: F401

URL = "/api/me/versions"


@pytest.fixture()
def client(_client):  # noqa: F811
    async def wipe():
        from app.db import database

        await database.versions.delete_many({})

    _client.portal.call(wipe)
    yield _client
    _client.portal.call(wipe)


def content(job):
    return {"de": {"personal": {"firstName": "Erika", "jobTitle": job}}, "en": {}}


def new(name, job="B", difference="Schwerpunkt anders"):
    return {"name": name, "difference": difference, **content(job)}


def names(client, **kw):
    return [v["name"] for v in client.get(URL, **kw).json()["versions"]]


def test_vorhandenes_profil_ist_die_standardversion(client):
    assert client.get(URL).json() == {"versions": [{"id": "standard", "name": "Standard", "difference": ""}]}
    assert client.get(f"{URL}/standard").status_code == 404
    client.put("/api/me", json=PROFILE)
    assert client.get(f"{URL}/standard").json()["de"]["work"][0]["employer"] == "ACME"
    client.put(f"{URL}/standard", json=content("Neu"))
    assert client.get("/api/me").json()["de"]["personal"]["jobTitle"] == "Neu"


def test_versionen_sind_unabhaengig(client):
    client.put("/api/me", json=content("Standard-Job"))
    r = client.post(URL, json=new("  Angebot   Bank ", "Bank-Job"))
    assert r.status_code == 201
    bank = r.json()
    assert bank["name"] == "Angebot Bank"
    assert client.put(f"{URL}/{bank['id']}", json=content("Anderer Job")).status_code == 200

    assert client.get(f"{URL}/{bank['id']}").json()["de"]["personal"]["jobTitle"] == "Anderer Job"
    assert client.get("/api/me").json()["de"]["personal"]["jobTitle"] == "Standard-Job"
    assert names(client) == ["Standard", "Angebot Bank"]


def test_umbenennen_behaelt_inhalt(client):
    client.put("/api/me", json=content("A"))
    vid = client.post(URL, json=new("Eins")).json()["id"]
    assert client.patch(f"{URL}/{vid}", json={"name": "Zwei", "difference": "Kürzer"}).json() == {
        "id": vid,
        "name": "Zwei",
        "difference": "Kürzer",
    }
    assert client.get(f"{URL}/{vid}").json()["de"]["personal"]["jobTitle"] == "B"
    # Nur Groß-/Kleinschreibung ändern geht
    assert client.patch(f"{URL}/{vid}", json={"name": "ZWEI", "difference": "Kürzer"}).status_code == 200
    assert client.patch(f"{URL}/standard", json={"name": "Allgemein"}).status_code == 200
    # Speichern lässt den Namen stehen
    client.put("/api/me", json=content("C"))
    assert names(client) == ["Allgemein", "ZWEI"]


def test_namen_sind_eindeutig_und_gueltig(client):
    client.put("/api/me", json=content("A"))
    vid = client.post(URL, json=new("Eins")).json()["id"]
    client.post(URL, json=new("Zwei"))
    for name in ("eins", "STANDARD"):
        assert client.post(URL, json=new(name)).status_code == 409
    assert client.patch(f"{URL}/{vid}", json={"name": "zwei", "difference": "x"}).status_code == 409
    assert client.patch(f"{URL}/{vid}", json={"name": "standard", "difference": "x"}).status_code == 409
    assert client.patch(f"{URL}/standard", json={"name": "Eins"}).status_code == 409
    for name in ("", "   ", None, 5, "x" * 81):
        assert client.post(URL, json=new(name)).status_code == 400
    assert client.post(URL, json={**new("Leer"), "de": {}}).status_code == 400


def test_unterschied_ist_pflicht(client):
    client.put("/api/me", json=content("A"))
    for difference in ("", "  ", None, "x" * 301):
        assert client.post(URL, json=new("Eins", difference=difference)).status_code == 400
    created = client.post(URL, json=new("Eins", difference="Nur Bankprojekte")).json()
    assert created["difference"] == "Nur Bankprojekte"
    assert client.patch(f"{URL}/{created['id']}", json={"name": "Eins"}).status_code == 400
    # Am Standard ist die Angabe freiwillig
    client.patch(f"{URL}/standard", json={"name": "Standard", "difference": "Alles"})
    assert [v["difference"] for v in client.get(URL).json()["versions"]] == ["Alles", "Nur Bankprojekte"]


def test_loeschen(client):
    client.put("/api/me", json=content("A"))
    vid = client.post(URL, json=new("Weg")).json()["id"]
    assert client.delete(f"{URL}/{vid}").status_code == 204
    assert client.delete(f"{URL}/{vid}").status_code == 404
    # Eine gelöschte Version lebt durch Speichern nicht wieder auf
    assert client.put(f"{URL}/{vid}", json=content("B")).status_code == 404
    assert client.get(f"{URL}/kaputt").status_code == 404
    assert client.delete(f"{URL}/standard").status_code == 400
    assert names(client) == ["Standard"]


def test_fremde_versionen_sind_unsichtbar(client):
    anna, ben = {"X-User-Id": "anna"}, {"X-User-Id": "ben"}
    vid = client.post(URL, json=new("Geheim", "A"), headers=anna).json()["id"]
    assert names(client, headers=ben) == ["Standard"]
    assert client.get(f"{URL}/{vid}", headers=ben).status_code == 404
    assert client.put(f"{URL}/{vid}", json=content("X"), headers=ben).status_code == 404
    assert client.patch(f"{URL}/{vid}", json={"name": "X", "difference": "x"}, headers=ben).status_code == 404
    assert client.delete(f"{URL}/{vid}", headers=ben).status_code == 404
    # Gleicher Name bei einer anderen Person ist erlaubt
    assert client.post(URL, json=new("Geheim"), headers=ben).status_code == 201


def test_hoechstzahl(client, monkeypatch):
    from app.routes import versions

    monkeypatch.setattr(versions, "MAX_VERSIONS", 2)
    assert client.post(URL, json=new("Eins")).status_code == 201
    assert client.post(URL, json=new("Zwei")).status_code == 409

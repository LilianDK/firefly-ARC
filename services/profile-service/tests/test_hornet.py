"""Projekte aus hornet-ARC suchen und nachschlagen."""

import httpx
import pytest
from fastapi.testclient import TestClient

from app import config, hornet
from app.main import app


def ref(i, **extra):
    return {
        "id": f"id{i}", "refnr": f"hornet-arc-{i:04d}", "name": f"Projekt {i}", "kunde": "Kunde (fiktiv)",
        "von": "2025-03", "bis": "2026-02", "laufend": False, "volumenPT": 420, "volumenEUR": 386000,
        "klassifizierung": "Intern", "beschreibung": "Portal", "situation": "Alt", "herausforderungen": "Viele",
        "loesung": "Neu", "sharepoint": "https://sharepoint.example/x", **extra,
    }


@pytest.fixture()
def env(monkeypatch):
    calls: list = []
    answer = {"response": httpx.Response(200, json=[ref(1), ref(2, klassifizierung="Streng vertraulich", laufend=True, bis="")])}

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if isinstance(answer["response"], Exception):
            raise answer["response"]
        return answer["response"]

    real = httpx.AsyncClient
    monkeypatch.setattr(hornet.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(config, "HORNET_URL", "http://hornet")
    with TestClient(app) as client:
        yield client, calls, answer


def test_suche(env):
    client, calls, _ = env
    body = client.get("/api/hornet/projects", params={"q": " Portal Kunde "}).json()
    assert calls[0].url.path == "/api/referenzen" and calls[0].url.params["q"] == "Portal Kunde"
    assert body["total"] == 2
    first, second = body["projects"]
    assert (first["id"], first["title"], first["from"], first["to"], first["current"]) == ("id1", "Projekt 1", "2025-03", "2026-02", False)
    assert first["context"] == {"situation": "Alt", "challenges": "Viele", "solution": "Neu"}
    assert first["confidential"] is False
    assert second["confidential"] is True and second["current"] is True
    # Volumen und SharePoint-Link bleiben in hornet
    assert "386000" not in str(body) and "sharepoint" not in str(body)


def test_fehlende_einstufung_gilt_als_vertraulich():
    assert hornet.project({"id": "x", "name": "y"})["confidential"] is True


def test_suche_begrenzt_treffer(env):
    client, _, answer = env
    answer["response"] = httpx.Response(200, json=[ref(i) for i in range(50)])
    body = client.get("/api/hornet/projects").json()
    assert len(body["projects"]) == hornet.MAX_RESULTS and body["total"] == 50


def test_nachschlagen(env):
    client, calls, _ = env
    body = client.post("/api/hornet/projects/lookup", json={"ids": ["id2", "weg", "id2"]}).json()
    assert [p["id"] for p in body["projects"]] == ["id2"]
    assert body["missing"] == ["weg"]
    calls.clear()
    assert client.post("/api/hornet/projects/lookup", json={"ids": []}).json() == {"projects": [], "missing": []}
    assert not calls
    for bad in ({"ids": "id1"}, {"ids": [1]}, [], {}):
        assert client.post("/api/hornet/projects/lookup", json=bad).status_code == 400


@pytest.mark.parametrize("response", [
    httpx.ConnectError("aus"), httpx.Response(500), httpx.Response(200, text="<html>"), httpx.Response(200, json={"a": 1}),
])
def test_hornet_nicht_erreichbar(env, response):
    client, _, answer = env
    answer["response"] = response
    assert client.get("/api/hornet/projects").status_code == 502
    # Ausfall darf nicht wie „gelöscht“ aussehen
    assert client.post("/api/hornet/projects/lookup", json={"ids": ["id1"]}).status_code == 502


def test_abgeschaltet_und_ohne_login(env, monkeypatch):
    client, calls, _ = env
    monkeypatch.setattr(config, "HORNET_URL", "")
    assert client.get("/api/hornet/projects").status_code == 503
    monkeypatch.setattr(config, "DEFAULT_USER_ID", "")
    assert client.get("/api/hornet/projects").status_code == 401
    assert not calls

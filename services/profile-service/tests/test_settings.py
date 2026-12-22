"""KI-Verbindung: kommt nur aus der Umgebung (Argo-CD-Manifest bzw. .env)."""

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import config, cv_import
from app.main import app

from .test_import import DE, EN


def llm_transport(calls):
    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        path = request.url.path
        if path == "/extract":
            return httpx.Response(200, json={"text": "Anna Beispiel Lebenslauf"})
        if path == "/health":
            return httpx.Response(200, json={"ok": True})
        if request.url.host == "secure.llm" and request.headers.get("authorization") != "Bearer geheim":
            return httpx.Response(401)
        if path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "gemma-4"}, {"id": "qwen"}]})
        if path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "qwen2.5:7b"}]})
        if path.endswith("/chat/completions"):
            body = json.loads(request.content)
            lang = "en" if "„en“" in body["messages"][0]["content"] else "de"
            content = json.dumps(EN if lang == "en" else DE)
            return httpx.Response(200, json={"model": body["model"], "choices": [{"message": {"content": content}, "finish_reason": "stop"}]})
        return httpx.Response(404)
    return httpx.MockTransport(handler)


@pytest.fixture()
def env(monkeypatch):
    calls: list = []
    real = httpx.AsyncClient
    transport = llm_transport(calls)
    monkeypatch.setattr(cv_import.httpx, "AsyncClient", lambda **kw: real(transport=transport, **kw))
    monkeypatch.setattr(config, "LLM_PROVIDER", "ollama")
    monkeypatch.setattr(config, "OLLAMA_URL", "http://ollama:11434")
    monkeypatch.setattr(config, "OLLAMA_MODEL", "qwen2.5:7b")
    monkeypatch.setattr(config, "LLM_API_KEY", "")
    with TestClient(app) as client:
        yield client, calls


@pytest.fixture()
def secure(env, monkeypatch):
    """Interner OpenAI-kompatibler Server, wie ihn der Chart aus llm.* einträgt."""
    for key, value in {
        "LLM_PROVIDER": "openai", "LLM_BASE_URL": "https://secure.llm/api/v1", "LLM_MODEL": "gemma-4",
        "LLM_API_KEY": "geheim", "LLM_RESPONSE_FORMAT": "none", "LLM_VERIFY_TLS": False,
    }.items():
        monkeypatch.setattr(config, key, value)
    return env


def test_status_aus_der_umgebung(env):
    client, _ = env
    body = client.get("/api/status").json()
    assert body["ok"] is True and body["extractor"] is True and body["llm"]["model"] == "qwen2.5:7b"


def test_status_mit_internem_server(secure, monkeypatch):
    client, _ = secure
    r = client.get("/api/status")
    assert r.json()["ok"] is True and r.json()["llm"]["model"] == "gemma-4" and "geheim" not in r.text
    monkeypatch.setattr(config, "LLM_MODEL", "fehlt")
    llm = client.get("/api/status").json()["llm"]
    assert llm["ok"] is False and "fehlt" in llm["message"]
    monkeypatch.setattr(config, "LLM_API_KEY", "falsch")
    llm = client.get("/api/status").json()["llm"]
    assert llm["ok"] is False and "API-Schlüssel" in llm["message"]


def test_frueher_gespeicherte_verbindung_wird_ignoriert(env):
    """Früher überschrieb das Dokument settings/llm in MongoDB die Umgebung."""
    from app.db import database

    client, _ = env
    old = {"_id": "llm", "provider": "openai", "baseUrl": "https://alt.llm/v1", "model": "alt"}

    async def insert():
        await database.db["settings"].replace_one({"_id": "llm"}, old, upsert=True)

    async def remove():
        await database.db["settings"].delete_one({"_id": "llm"})

    client.portal.call(insert)
    try:
        assert client.get("/api/status").json()["llm"]["model"] == "qwen2.5:7b"
    finally:
        client.portal.call(remove)


def test_verbindung_ist_ueber_die_api_nicht_aenderbar(env):
    client, _ = env
    for method in ("GET", "PUT", "DELETE"):
        assert client.request(method, "/api/settings/llm").status_code == 404
    assert client.post("/api/settings/llm/test", json={}).status_code == 404


def test_import_nutzt_die_umgebung(secure):
    client, calls = secure
    r = client.post("/api/me/import", files={"file": ("cv.pdf", b"%PDF-1.4 x", "application/pdf")})
    assert r.status_code == 200, r.text
    assert r.json()["de"]["personal"]["lastName"] == "Beispiel"
    chats = [c for c in calls if c.url.path.endswith("/chat/completions")]
    assert len(chats) == 2
    assert str(chats[0].url) == "https://secure.llm/api/v1/chat/completions"
    assert chats[0].headers["authorization"] == "Bearer geheim"
    payload = json.loads(chats[0].content)
    assert payload["model"] == "gemma-4" and "response_format" not in payload

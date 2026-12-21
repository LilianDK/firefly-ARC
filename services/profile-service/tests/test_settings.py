"""KI-Verbindung: Einstellung in der Oberfläche, gespeichert in MongoDB."""

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import config, cv_import, llm_settings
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


async def _wipe():
    from app.db import database

    await database.settings.delete_many({})
    llm_settings._invalidate()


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
        client.portal.call(_wipe)
        yield client, calls
        client.portal.call(_wipe)


SECURE = {
    "provider": "openai", "baseUrl": "https://secure.llm/api/v1/", "model": "gemma-4",
    "apiKey": "geheim", "jsonMode": False, "verifyTls": False,
}


def test_standard_kommt_aus_der_umgebung(env):
    client, _ = env
    body = client.get("/api/settings/llm").json()
    assert body["source"] == "env"
    assert body["provider"] == "ollama" and body["baseUrl"] == "http://ollama:11434" and body["model"] == "qwen2.5:7b"
    assert body["apiKeySet"] is False


def test_speichern_ohne_schluessel_herauszugeben(env):
    client, _ = env
    r = client.put("/api/settings/llm", json=SECURE)
    assert r.status_code == 200
    body = r.json()
    assert body["source"] == "saved" and body["baseUrl"] == "https://secure.llm/api/v1"
    assert body["apiKeySet"] is True and body["jsonMode"] is False and body["verifyTls"] is False
    assert "geheim" not in r.text and "geheim" not in client.get("/api/settings/llm").text

    # leerer Schlüssel = behalten
    body = client.put("/api/settings/llm", json={**SECURE, "apiKey": "", "model": "qwen"}).json()
    assert body["apiKeySet"] is True and body["model"] == "qwen"
    # ausdrücklich löschen
    body = client.put("/api/settings/llm", json={**SECURE, "apiKey": "", "clearApiKey": True}).json()
    assert body["apiKeySet"] is False

    body = client.delete("/api/settings/llm").json()
    assert body["source"] == "env" and body["provider"] == "ollama"


def test_ungueltige_werte(env):
    client, _ = env
    assert client.put("/api/settings/llm", json={**SECURE, "baseUrl": "ftp://x"}).status_code == 400
    assert client.put("/api/settings/llm", json={**SECURE, "model": ""}).status_code == 400
    assert client.put("/api/settings/llm", json={**SECURE, "provider": "cloud"}).status_code == 400
    assert client.put("/api/settings/llm", json={**SECURE, "jsonMode": "ja"}).status_code == 400


def test_verbindung_testen(env):
    client, _ = env
    r = client.post("/api/settings/llm/test", json=SECURE).json()
    assert r["ok"] is True and r["models"] == ["gemma-4", "qwen"]
    r = client.post("/api/settings/llm/test", json={**SECURE, "model": "fehlt"}).json()
    assert r["ok"] is False and "fehlt" in r["message"]
    r = client.post("/api/settings/llm/test", json={**SECURE, "apiKey": "falsch"}).json()
    assert r["ok"] is False and "API-Schlüssel" in r["message"]
    # ungespeichert, leerer Schlüssel: gespeicherter wird verwendet
    client.put("/api/settings/llm", json=SECURE)
    r = client.post("/api/settings/llm/test", json={**SECURE, "apiKey": ""}).json()
    assert r["ok"] is True


def test_status(env):
    client, _ = env
    body = client.get("/api/status").json()
    assert body["ok"] is True and body["extractor"] is True and body["llm"]["model"] == "qwen2.5:7b"


def test_import_nutzt_gespeicherte_verbindung(env):
    client, calls = env
    client.put("/api/settings/llm", json=SECURE)
    r = client.post("/api/me/import", files={"file": ("cv.pdf", b"%PDF-1.4 x", "application/pdf")})
    assert r.status_code == 200, r.text
    assert r.json()["de"]["personal"]["lastName"] == "Beispiel"
    chats = [c for c in calls if c.url.path.endswith("/chat/completions")]
    assert len(chats) == 2
    assert str(chats[0].url) == "https://secure.llm/api/v1/chat/completions"
    assert chats[0].headers["authorization"] == "Bearer geheim"
    payload = json.loads(chats[0].content)
    assert payload["model"] == "gemma-4" and "response_format" not in payload

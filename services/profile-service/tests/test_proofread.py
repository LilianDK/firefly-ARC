"""Live-Korrekturvorschläge: Wortvergleich und Endpunkt, das LLM wird simuliert."""

import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import config, llm_settings, main, proofread
from app.main import app


def pairs(original, corrected):
    result = proofread.corrections(original, corrected)
    for c in result:
        utf16 = original.encode("utf-16-le")
        assert utf16[c["start"] * 2:c["end"] * 2].decode("utf-16-le") == c["original"]
    return [(c["original"], c["replacement"]) for c in result]


def test_wortvergleich():
    assert pairs("Langjährige Erfarung mit Python", "Langjährige Erfahrung mit Python") == [("Erfarung", "Erfahrung")]
    assert pairs("Ich weiß das es geht", "Ich weiß, dass es geht") == [("weiß das", "weiß, dass")]
    assert pairs("Alles richtig", "Alles richtig") == []
    # Emoji davor: Positionen wie in JavaScript
    assert pairs("🚀 Entwiklung", "🚀 Entwicklung") == [("Entwiklung", "Entwicklung")]


def test_einfuegen_und_streichen_mit_nachbarwort():
    assert pairs("Arbeit in Team", "Arbeit in einem Team") == [("in", "in einem")]
    assert pairs("Leitung des des Teams", "Leitung des Teams") == [("des des", "des")]
    assert pairs("Work on the project", "I work on the project") == [("Work", "I work")]
    assert pairs("Team arbeitet eng zusammen", "Das Team arbeitet sehr eng zusammen") == [("Team", "Das Team"), ("arbeitet", "arbeitet sehr")]
    # beide Einfügungen am selben Wort: ein Vorschlag, keine Überschneidung
    assert pairs("Team hilft Kunden", "Das Team oft hilft Kunden") == [("Team", "Das Team oft")]
    assert pairs("the the project", "the project") == [("the the", "the")]


def test_kein_schlusspunkt_und_keine_umformulierung():
    assert pairs("Leitung des Teams", "Leitung des Teams.") == []
    assert pairs("Leitung des Teams", "I managed a group of people at work") == []
    assert pairs("Leitung des Teams", "") == []


@pytest.fixture()
def llm(monkeypatch):
    """Simuliertes LLM; answer lässt sich je Test ersetzen."""
    state = {"calls": [], "answer": lambda request: httpx.Response(500)}

    async def handler(request: httpx.Request) -> httpx.Response:
        state["calls"].append(request)
        result = state["answer"](request)
        return await result if asyncio.iscoroutine(result) else result

    settings = {"value": llm_settings.LlmSettings("ollama", "http://ollama:11434", "qwen2.5:7b")}

    real = httpx.AsyncClient
    monkeypatch.setattr(llm_settings.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(llm_settings, "current", lambda: settings["value"])
    state["settings"] = settings
    with TestClient(app) as client:
        state["client"] = client
        yield state


def ollama(content):
    return lambda _request: httpx.Response(200, json={"message": {"content": content}})


def test_ollama(llm):
    llm["answer"] = ollama('{"corrected": "Viel Erfahrung"}')
    r = llm["client"].post("/api/proofread", json={"lang": "de", "text": "Viel Erfarung"})
    assert r.status_code == 200, r.text
    assert r.json() == {"corrections": [{"start": 5, "end": 13, "original": "Erfarung", "replacement": "Erfahrung"}]}
    payload = json.loads(llm["calls"][0].content)
    assert llm["calls"][0].url.path == "/api/chat" and payload["format"] == proofread.SCHEMA
    assert payload["options"]["num_ctx"] == config.OLLAMA_NUM_CTX
    assert "Deutsch" in payload["messages"][0]["content"]


def test_openai_kompatibel_ohne_json_modus(llm):
    llm["settings"]["value"] = llm_settings.LlmSettings("openai", "http://llm/v1", "gemma", "geheim", json_mode=False)
    answer = '<think>hm</think>```json\n{"corrected": "I have experience"}\n```'
    llm["answer"] = lambda _r: httpx.Response(200, json={"choices": [{"message": {"content": answer}}]})
    r = llm["client"].post("/api/proofread", json={"lang": "en", "text": "I has experience"})
    assert [c["replacement"] for c in r.json()["corrections"]] == ["have"]
    request = llm["calls"][0]
    assert request.url.path == "/v1/chat/completions" and request.headers["authorization"] == "Bearer geheim"
    assert "response_format" not in json.loads(request.content)
    assert "Englisch" in json.loads(request.content)["messages"][0]["content"]


def test_fehler_des_llm(llm):
    def request():
        return llm["client"].post("/api/proofread", json={"lang": "de", "text": "Viel Erfarung"})

    def post():
        return request().status_code

    def raising(exc):
        def answer(_request):
            raise exc
        return answer

    assert post() == 503
    llm["answer"] = raising(httpx.ConnectError("weg"))
    assert post() == 503
    # Die Oberfläche zeigt den Grund an, sonst wirkt jeder Fehler wie „nicht erreichbar“
    llm["answer"] = raising(httpx.ConnectError("[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed"))
    assert "Zertifikat" in request().json()["detail"]
    llm["answer"] = lambda _r: httpx.Response(401)
    assert "lehnt den Zugriff ab" in request().json()["detail"]
    llm["answer"] = raising(httpx.ReadTimeout("langsam"))
    assert post() == 504
    for broken in ("kein json", '["x"]', '{"corrected": null}', '{"andere": "x"}'):
        llm["answer"] = ollama(broken)
        assert post() == 502


def test_ungueltige_eingaben(llm):
    for body in ({"lang": "fr", "text": "x"}, {"lang": "de", "text": " "}, {"lang": "de", "text": 1},
                 {"lang": "de", "text": "x" * 2001}, ["de"]):
        assert llm["client"].post("/api/proofread", json=body).status_code == 400
    assert llm["calls"] == []


def test_abbruch_beendet_llm_anfrage(monkeypatch):
    cancelled = []

    async def slow(*_args):
        try:
            await asyncio.sleep(30)
        except asyncio.CancelledError:
            cancelled.append(True)
            raise

    class Gone:
        async def is_disconnected(self):
            return True

    monkeypatch.setattr(proofread, "proofread", slow)
    monkeypatch.setattr(llm_settings, "current", lambda: None)

    async def run():
        with pytest.raises(main.HTTPException) as exc:
            await main.proofread_text(Gone(), {"lang": "de", "text": "Hallo"}, "anna")
        assert exc.value.status_code == 499
        await asyncio.sleep(0)

    asyncio.run(run())
    assert cancelled == [True]

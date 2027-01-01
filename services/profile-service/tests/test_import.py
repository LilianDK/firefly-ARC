"""Initial Load: Text-Extraktor und LLM werden hier simuliert."""

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import config, cv_llm, cv_schema, uploads
from app.main import app

REAL_CLIENT = httpx.AsyncClient

DE = {
    "personal": {"title": "Dr.", "firstName": "Anna", "lastName": "Beispiel", "jobTitle": "Data Scientist",
                 "nationality": ["deutsch"], "about": ""},
    "work": [{"position": "Data Scientist", "employer": "Muster AG", "city": "München", "country": "Deutschland",
              "from": "2021-04", "to": "2023-01", "current": True, "description": "- Modelle bauen\n• Teams leiten"}],
    "education": [{"qualification": "M.Sc. Informatik", "organisation": "TU München", "city": "", "country": "",
                   "from": "2012", "to": "2014-09", "current": False, "fieldOfStudy": "", "thesis": "", "description": ""}],
    "languages": {"motherTongues": ["Deutsch"], "other": [
        {"language": "Englisch", "listening": "C1", "reading": "C1", "spokenProduction": "B2",
         "spokenInteraction": "B2", "writing": "", "certificate": ""}]},
    "digitalSkills": {"text": "Python\nSQL"},
    "projects": [], "certificates": [], "publications": [], "conferences": [], "memberships": [],
    "misc": {"text": "- Interesse an MLOps\n- Weiterbildung Projektleitung"},
}
EN = json.loads(json.dumps(DE))
EN["personal"].update(firstName="", jobTitle="Data scientist", nationality=["German"])
EN["misc"]["text"] = ""


def fake_transport(calls):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/extract":
            return httpx.Response(200, json={"kind": "pdf", "characters": 20, "text": "Anna Beispiel Lebenslauf"})
        if request.url.path == "/api/chat":
            body = json.loads(request.content)
            calls.append(body)
            lang = "en" if "„en“" in body["messages"][0]["content"] else "de"
            return httpx.Response(200, json={"message": {"content": json.dumps(EN if lang == "en" else DE)}})
        return httpx.Response(404)
    return httpx.MockTransport(handler)


@pytest.fixture()
def calls(monkeypatch):
    calls: list = []
    transport = fake_transport(calls)
    real = httpx.AsyncClient
    monkeypatch.setattr(uploads.httpx, "AsyncClient", lambda **kw: real(transport=transport, **kw))
    monkeypatch.setattr(config, "LLM_PROVIDER", "ollama")
    return calls


def test_import_returns_cleaned_draft(calls):
    with TestClient(app) as client:
        r = client.post("/api/me/import", files={"file": ("cv.pdf", b"%PDF-1.4 x", "application/pdf")})
    assert r.status_code == 200, r.text
    body = r.json()
    de, en = body["de"], body["en"]
    assert len(calls) == 2 and calls[0]["format"] == cv_schema.CV_SCHEMA
    # leere Felder fallen weg, laufende Tätigkeit ohne Enddatum, Aufzählungszeichen weg
    assert "about" not in de["personal"] and "projects" not in de
    assert de["work"][0]["current"] is True and "to" not in de["work"][0]
    assert de["work"][0]["description"] == "Modelle bauen\nTeams leiten"
    # ungültiges Datum (nur Jahr) wird verworfen
    assert "from" not in de["education"][0] and de["education"][0]["to"] == "2014-09"
    assert de["languages"]["other"][0] == {"language": "Englisch", "listening": "C1", "reading": "C1",
                                           "spokenProduction": "B2", "spokenInteraction": "B2"}
    # Sonstiges: Freitext, leer fällt weg
    assert de["misc"] == {"text": "Interesse an MLOps\nWeiterbildung Projektleitung"} and "misc" not in en
    # Name gilt für beide Sprachen
    assert en["personal"]["firstName"] == "Anna" and en["personal"]["jobTitle"] == "Data scientist"
    assert body["source"]["filename"] == "cv.pdf"
    # nichts gespeichert
    with TestClient(app) as client:
        assert client.get("/api/me", headers={"X-User-Id": "import-test"}).status_code == 404


def test_import_rejects_empty_file(calls):
    with TestClient(app) as client:
        r = client.post("/api/me/import", files={"file": ("cv.pdf", b"", "application/pdf")})
    assert r.status_code == 400


def test_import_reports_missing_model(monkeypatch):
    def handler(request):
        if request.url.path == "/extract":
            return httpx.Response(200, json={"text": "x"})
        return httpx.Response(404, json={"error": "model not found"})
    real = httpx.AsyncClient
    monkeypatch.setattr(uploads.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(config, "LLM_PROVIDER", "ollama")
    with TestClient(app) as client:
        r = client.post("/api/me/import", files={"file": ("cv.pdf", b"%PDF", "application/pdf")})
    assert r.status_code == 503 and "nicht vorhanden" in r.json()["detail"]


def test_extractor_errors_are_passed_on(monkeypatch):
    def handler(request):
        return httpx.Response(415, json={"detail": "Bitte eine PDF- oder Word-Datei (.docx) hochladen."})
    real = httpx.AsyncClient
    monkeypatch.setattr(uploads.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    with TestClient(app) as client:
        r = client.post("/api/me/import", files={"file": ("a.txt", b"hi", "text/plain")})
    assert r.status_code == 415 and ".docx" in r.json()["detail"]


# ---------------------------------------------------------------- OpenAI-kompatibler lokaler Server


def openai_transport(calls, content_for=None, status=200):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/extract":
            return httpx.Response(200, json={"text": "Anna Beispiel Lebenslauf"})
        if request.url.path == "/v1/chat/completions":
            body = json.loads(request.content)
            calls.append({"body": body, "headers": dict(request.headers), "url": str(request.url)})
            if status != 200:
                return httpx.Response(status, json={"error": {"message": "nope"}})
            lang = "en" if "„en“" in body["messages"][0]["content"] else "de"
            data = EN if lang == "en" else DE
            content = content_for(data) if content_for else json.dumps(data)
            return httpx.Response(200, json={
                "model": body["model"],
                "choices": [{"message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 50},
            })
        return httpx.Response(404)
    return httpx.MockTransport(handler)


@pytest.fixture()
def openai_server(monkeypatch):
    def setup(content_for=None, status=200, **settings):
        calls: list = []
        real = httpx.AsyncClient
        transport = openai_transport(calls, content_for, status)
        monkeypatch.setattr(uploads.httpx, "AsyncClient", lambda **kw: real(transport=transport, **kw))
        monkeypatch.setattr(config, "LLM_PROVIDER", "openai")
        monkeypatch.setattr(config, "LLM_BASE_URL", "http://llm.local:1234/v1/")
        monkeypatch.setattr(config, "LLM_MODEL", "qwen2.5-7b-instruct")
        monkeypatch.setattr(config, "LLM_API_KEY", "")
        monkeypatch.setattr(config, "LLM_RESPONSE_FORMAT", "json_schema")
        for key, value in settings.items():
            monkeypatch.setattr(config, key, value)
        return calls
    return setup


def _import():
    with TestClient(app) as client:
        return client.post("/api/me/import", files={"file": ("cv.pdf", b"%PDF-1.4 x", "application/pdf")})


def test_openai_compatible_server(openai_server):
    calls = openai_server()
    r = _import()
    assert r.status_code == 200, r.text
    assert len(calls) == 2
    first = calls[0]
    assert first["url"] == "http://llm.local:1234/v1/chat/completions"
    assert first["body"]["model"] == "qwen2.5-7b-instruct" and first["body"]["temperature"] == 0
    assert first["body"]["response_format"]["json_schema"]["schema"] == cv_schema.CV_SCHEMA
    assert "authorization" not in first["headers"]
    body = r.json()
    assert body["de"]["work"][0]["description"] == "Modelle bauen\nTeams leiten"
    assert body["en"]["personal"]["firstName"] == "Anna"


def test_openai_api_key_and_json_object(openai_server):
    calls = openai_server(LLM_API_KEY="geheim", LLM_RESPONSE_FORMAT="json_object")
    assert _import().status_code == 200
    assert calls[0]["headers"]["authorization"] == "Bearer geheim"
    assert calls[0]["body"]["response_format"] == {"type": "json_object"}
    # ohne Schema-Zwang steht das Schema im Prompt
    assert "JSON-Schema" in calls[0]["body"]["messages"][0]["content"]


def test_openai_without_response_format_tolerates_think_and_fences(openai_server):
    calls = openai_server(
        content_for=lambda d: "<think>Ich überlege …</think>\n```json\n" + json.dumps(d) + "\n```",
        LLM_RESPONSE_FORMAT="none",
    )
    r = _import()
    assert r.status_code == 200, r.text
    assert "response_format" not in calls[0]["body"]
    assert r.json()["de"]["personal"]["lastName"] == "Beispiel"


def test_openai_requires_model(openai_server):
    openai_server(LLM_MODEL="")
    r = _import()
    assert r.status_code == 503 and "Kein Modell" in r.json()["detail"]


def test_openai_unknown_model(openai_server):
    openai_server(status=404)
    r = _import()
    assert r.status_code == 503 and "qwen2.5-7b-instruct" in r.json()["detail"]


def test_openai_schema_not_supported_hint(openai_server):
    openai_server(status=400)
    r = _import()
    assert r.status_code == 502 and "LLM_RESPONSE_FORMAT" in r.json()["detail"]


def test_openai_server_unreachable(monkeypatch):
    def handler(request):
        if request.url.path == "/extract":
            return httpx.Response(200, json={"text": "x"})
        raise httpx.ConnectError("refused")
    real = httpx.AsyncClient
    monkeypatch.setattr(uploads.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(config, "LLM_PROVIDER", "openai")
    monkeypatch.setattr(config, "LLM_MODEL", "m")
    r = _import()
    assert r.status_code == 502 and "LLM_BASE_URL" in r.json()["detail"]


def test_unknown_provider_is_rejected(monkeypatch):
    def handler(request):
        return httpx.Response(200, json={"text": "x"})
    real = httpx.AsyncClient
    monkeypatch.setattr(uploads.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(config, "LLM_PROVIDER", "anthropic")
    r = _import()
    assert r.status_code == 503 and "LLM_PROVIDER" in r.json()["detail"]


# ---------------------------------------------------------------- Antworten, die nicht dem Schema folgen


@pytest.mark.parametrize("changes, section, expected", [
    ({"personal": None}, "personal", {}),
    ({"personal": "Anna Beispiel"}, "personal", {}),
    ({"languages": None}, "languages", {"other": [], "motherTongues": []}),
    ({"languages": ["Deutsch"]}, "languages", {"other": [{"language": "Deutsch"}], "motherTongues": []}),
    ({"work": ["Data Scientist"]}, "work", [{"position": "Data Scientist"}]),
    ({"work": {"position": "Data Scientist"}}, "work", [{"position": "Data Scientist"}]),
    ({"work": [{"position": "Dev", "description": ["- A", "- B"], "current": "true", "to": None}]},
     "work", [{"position": "Dev", "description": "A\nB", "current": True}]),
    ({"digitalSkills": ["Python", "SQL"]}, "digitalSkills", {"text": "Python\nSQL"}),
])
def test_answer_not_following_schema(openai_server, changes, section, expected):
    openai_server(content_for=lambda d: json.dumps({**d, **changes}), LLM_RESPONSE_FORMAT="none")
    r = _import()
    assert r.status_code == 200, r.text
    assert r.json()["de"][section] == expected


def test_answer_nested_under_language(openai_server):
    openai_server(content_for=lambda d: json.dumps({"en" if d is EN else "de": d}), LLM_RESPONSE_FORMAT="none")
    r = _import()
    assert r.status_code == 200, r.text
    assert r.json()["de"]["work"][0]["employer"] == "Muster AG" and r.json()["en"]["work"]


def test_answer_without_known_sections(openai_server):
    openai_server(content_for=lambda d: '{"antwort": "kein Lebenslauf"}', LLM_RESPONSE_FORMAT="none")
    r = _import()
    assert r.status_code == 502 and "unerwartetes Format" in r.json()["detail"]


# ---------------------------------------------------------------- Streaming und abgebrochene Anfragen


def _sse(data, *, finished=True):
    text = json.dumps(data)
    chunks = [{"choices": [{"delta": {"content": text[i:i + 40]}}]} for i in range(0, len(text), 40)]
    if finished:
        chunks.append({"choices": [{"delta": {}, "finish_reason": "stop"}]})
    lines = [f"data: {json.dumps(chunk)}\n\n" for chunk in chunks] + (["data: [DONE]\n\n"] if finished else [])
    return httpx.Response(200, headers={"content-type": "text/event-stream"}, content="".join(lines).encode())


@pytest.fixture()
def stream_server(openai_server, monkeypatch):
    """LLM-Server mit Streaming. ``whole`` beantwortet die Anfrage nach dem ganzen Lebenslauf."""
    def setup(whole):
        openai_server()
        requests = []

        def handler(request):
            if request.url.path == "/extract":
                return httpx.Response(200, json={"text": "Anna Beispiel Lebenslauf"})
            body = json.loads(request.content)
            requests.append(body)
            keys = body["response_format"]["json_schema"]["schema"]["required"]
            data = EN if "„en“" in body["messages"][0]["content"] else DE
            if len(keys) == len(cv_schema.CV_SCHEMA["required"]):
                return whole(data)
            return _sse({key: data[key] for key in keys})

        monkeypatch.setattr(uploads.httpx, "AsyncClient", lambda **kw: REAL_CLIENT(transport=httpx.MockTransport(handler), **kw))
        return requests
    return setup


def test_openai_stream(stream_server):
    requests = stream_server(_sse)
    r = _import()
    assert r.status_code == 200, r.text
    assert len(requests) == 2 and all(body["stream"] for body in requests)
    assert r.json()["de"]["work"][0]["employer"] == "Muster AG"


def _connection_lost(_data):
    raise httpx.RemoteProtocolError("peer closed connection")


@pytest.mark.parametrize("whole", [
    lambda data: httpx.Response(504, text="upstream request timeout"),
    lambda data: _sse(data, finished=False),
    _connection_lost,
])
def test_interrupted_request_is_repeated_in_sections(stream_server, whole):
    requests = stream_server(whole)
    r = _import()
    assert r.status_code == 200, r.text
    assert len(requests) == 2 * (1 + len(cv_llm.SECTION_GROUPS))
    de = r.json()["de"]
    assert de["work"][0]["employer"] == "Muster AG" and de["education"] and de["digitalSkills"] and de["misc"]


def test_section_groups_cover_schema():
    assert sorted(key for group in cv_llm.SECTION_GROUPS for key in group) == sorted(cv_schema.CV_SCHEMA["required"])


@pytest.mark.parametrize("status, text", [(504, "Fehler 504"), (500, "Fehler 500"), (429, "ausgelastet"), (413, "Fehler 413")])
def test_error_names_status(openai_server, status, text):
    openai_server(status=status)
    assert text in _import().json()["detail"]

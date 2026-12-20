"""Initial Load: Text-Extraktor und LLM werden hier simuliert."""

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import config, cv_import
from app.main import app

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
}
EN = json.loads(json.dumps(DE))
EN["personal"].update(firstName="", jobTitle="Data scientist", nationality=["German"])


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
    monkeypatch.setattr(cv_import.httpx, "AsyncClient", lambda **kw: real(transport=transport, **kw))
    monkeypatch.setattr(config, "LLM_PROVIDER", "ollama")
    return calls


def test_import_returns_cleaned_draft(calls):
    with TestClient(app) as client:
        r = client.post("/api/me/import", files={"file": ("cv.pdf", b"%PDF-1.4 x", "application/pdf")})
    assert r.status_code == 200, r.text
    body = r.json()
    de, en = body["de"], body["en"]
    assert len(calls) == 2 and calls[0]["format"] == cv_import.CV_SCHEMA
    # leere Felder fallen weg, laufende Tätigkeit ohne Enddatum, Aufzählungszeichen weg
    assert "about" not in de["personal"] and "projects" not in de
    assert de["work"][0]["current"] is True and "to" not in de["work"][0]
    assert de["work"][0]["description"] == "Modelle bauen\nTeams leiten"
    # ungültiges Datum (nur Jahr) wird verworfen
    assert "from" not in de["education"][0] and de["education"][0]["to"] == "2014-09"
    assert de["languages"]["other"][0] == {"language": "Englisch", "listening": "C1", "reading": "C1",
                                           "spokenProduction": "B2", "spokenInteraction": "B2"}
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
    monkeypatch.setattr(cv_import.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(config, "LLM_PROVIDER", "ollama")
    with TestClient(app) as client:
        r = client.post("/api/me/import", files={"file": ("cv.pdf", b"%PDF", "application/pdf")})
    assert r.status_code == 503 and "noch nicht geladen" in r.json()["detail"]


def test_extractor_errors_are_passed_on(monkeypatch):
    def handler(request):
        return httpx.Response(415, json={"detail": "Bitte eine PDF- oder Word-Datei (.docx) hochladen."})
    real = httpx.AsyncClient
    monkeypatch.setattr(cv_import.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    with TestClient(app) as client:
        r = client.post("/api/me/import", files={"file": ("a.txt", b"hi", "text/plain")})
    assert r.status_code == 415 and ".docx" in r.json()["detail"]

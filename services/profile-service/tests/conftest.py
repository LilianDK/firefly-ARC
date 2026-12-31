"""Gemeinsames für die Tests: simuliertes LLM, Projektreferenzen."""

import asyncio

import httpx
import pytest
from fastapi.testclient import TestClient

from app import config, llm_settings
from app.db import database
from app.hornet import uebersetzung
from app.main import app

# Nie gegen die echte Datenbank testen: die Fixtures unten leeren Sammlungen
config.MONGODB_DB = "firefly_arc_test"


@pytest.fixture(autouse=True)
def no_background_translation(monkeypatch):
    """Der Hintergrundlauf würde das simulierte LLM stören. test_uebersetzung.py ruft ihn selbst auf."""
    monkeypatch.setattr(uebersetzung.arbeiter, "start", lambda: None)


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


@pytest.fixture()
def reference():
    """Gültige Eingabe für eine Projektreferenz."""
    return {
        "name": "Projekt A", "kunde": "Kunde A", "von": "2024", "bis": "2024-05", "laufend": False, "volumenPT": 420,
        "volumenEUR": 386000, "klassifizierung": "Intern", "beschreibung": "Kurz", "situation": "Alt",
        "herausforderungen": "Viele", "loesung": "Neu", "sonstiges": "", "abteilung": "ISEC",
        "sharepoint": "https://sharepoint.example/a?b=1&c=2", "kritis": "Kein KRITIS", "themen": [],
    }


@pytest.fixture()
def references(reference):
    """API mit leerer Sammlung und eine Funktion, die Referenzen anlegt."""
    with TestClient(app) as client:
        def clear():
            for name in ("project_references", "counters", "translation_log"):
                client.portal.call(database.db[name].delete_many, {})

        def add(**values):
            response = client.post("/api/referenzen", json={**reference, **values})
            assert response.status_code == 201, response.text
            return response.json()

        clear()
        yield client, add
        clear()

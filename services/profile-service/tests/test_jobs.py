"""Uploads, die länger dauern als eine Anfrage: 202 und Abholen des Ergebnisses."""

import asyncio

import pytest
from fastapi.testclient import TestClient

from app import config, jobs
from app.main import app
from app.routes import profile, references

FILE = {"file": ("cv.pdf", b"%PDF", "application/pdf")}


@pytest.fixture()
def slow(monkeypatch):
    """Ein Modell, das erst antwortet, wenn der Test es freigibt."""
    state = {"release": False, "fail": None}

    async def work(*_args):
        while not state["release"]:
            await asyncio.sleep(0.01)
        if state["fail"]:
            raise state["fail"]
        return {"ok": True}

    monkeypatch.setattr(config, "PORTAL_URL", "")
    monkeypatch.setattr(jobs, "WAIT_SECONDS", 0.05)
    monkeypatch.setattr(profile, "_import_cv", work)
    monkeypatch.setattr(references, "_read_document", work)
    with TestClient(app) as client:
        state["client"] = client
        yield state
        state["release"] = True


@pytest.mark.parametrize("path", ["/api/me/import", "/api/dokument-auslesen"])
def test_slow_upload_is_fetched_later(slow, path):
    client = slow["client"]
    r = client.post(path, files=FILE)
    assert r.status_code == 202
    job = f"/api/auftraege/{r.json()['auftrag']}"
    assert client.get(job).status_code == 202
    # fremde Ergebnisse bleiben unsichtbar
    assert client.get(job, headers={"X-User-Id": "jemand-anders"}).status_code == 404
    slow["release"] = True
    r = client.get(job)
    assert r.status_code == 200 and r.json() == {"ok": True}
    # geht die Antwort unterwegs verloren, lässt sie sich noch einmal holen
    assert client.get(job).json() == {"ok": True}


def test_error_of_slow_upload_is_reported(slow):
    slow["fail"] = profile.HTTPException(502, "Der LLM-Server hat einen Fehler gemeldet.")
    job = slow["client"].post("/api/me/import", files=FILE).json()["auftrag"]
    slow["release"] = True
    r = slow["client"].get(f"/api/auftraege/{job}")
    assert r.status_code == 502 and r.json()["detail"] == "Der LLM-Server hat einen Fehler gemeldet."


def test_unknown_job(slow):
    r = slow["client"].get("/api/auftraege/gibt-es-nicht")
    assert r.status_code == 404 and "erneut hochladen" in r.json()["detail"]


def test_results_are_dropped(slow, monkeypatch):
    monkeypatch.setattr(jobs, "KEEP_SECONDS", 0)
    slow["release"] = True
    client = slow["client"]
    assert client.post("/api/me/import", files=FILE).status_code == 200
    client.get("/api/health")
    assert not jobs._jobs

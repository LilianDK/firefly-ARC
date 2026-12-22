"""Gemeinsames für die Tests von Korrektur und Übersetzung: das LLM wird simuliert."""

import asyncio

import httpx
import pytest
from fastapi.testclient import TestClient

from app import llm_settings
from app.main import app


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

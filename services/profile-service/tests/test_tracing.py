"""Langfuse-Tracing: Spans werden lokal abgefangen, es wird nichts verschickt."""

import uuid

import pytest
from fastapi.testclient import TestClient
from langfuse import Langfuse
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from app import config, tracing
from app.main import app

from .test_import import calls  # noqa: F401  (Fixture: Extraktor und Ollama simuliert)


@pytest.fixture()
def spans(monkeypatch):
    exporter = InMemorySpanExporter()
    client = Langfuse(public_key=f"pk-lf-{uuid.uuid4()}", secret_key="sk-lf-test", base_url="http://localhost:9", span_exporter=exporter)
    monkeypatch.setattr(tracing, "_client", client)
    monkeypatch.setattr(tracing, "init", lambda: None)
    monkeypatch.setattr(tracing, "shutdown", lambda: None)

    def finished():
        client.flush()
        return {s.name: s for s in exporter.get_finished_spans()}

    yield finished
    client.shutdown()


def _attrs(span) -> dict:
    return dict(span.attributes or {})


def test_import_creates_trace(calls, spans):  # noqa: F811
    with TestClient(app) as client:
        r = client.post("/api/me/import", files={"file": ("cv.pdf", b"%PDF-1.4 x", "application/pdf")},
                        headers={"X-User-Id": "anna"})
    assert r.status_code == 200, r.text
    found = spans()
    assert {"lebenslauf-import", "text-extraktion", "llm-zuordnung-de", "llm-zuordnung-en", "nachbearbeitung"} <= set(found)
    root = _attrs(found["lebenslauf-import"])
    assert root.get("user.id") == "anna"
    gen = _attrs(found["llm-zuordnung-de"])
    assert gen.get("langfuse.observation.type") == "generation"
    assert gen.get("langfuse.observation.model.name") == config.OLLAMA_MODEL
    assert "Anna Beispiel" in gen.get("langfuse.observation.input", "")
    # alle Spans gehören zu einem Trace
    assert len({s.context.trace_id for s in found.values()}) == 1


def test_capture_content_off(calls, spans, monkeypatch):  # noqa: F811
    monkeypatch.setattr(config, "LANGFUSE_CAPTURE_CONTENT", False)
    with TestClient(app) as client:
        r = client.post("/api/me/import", files={"file": ("cv.pdf", b"%PDF-1.4 x", "application/pdf")})
    assert r.status_code == 200
    found = spans()
    assert "llm-zuordnung-de" in found
    for span in found.values():
        values = " ".join(str(v) for v in _attrs(span).values())
        assert "Anna" not in values and "cv.pdf" not in values, span.name


def test_errors_are_marked(monkeypatch, spans):
    import httpx

    from app import cv_import

    def handler(request):
        if request.url.path == "/extract":
            return httpx.Response(200, json={"text": "x"})
        return httpx.Response(404)
    real = httpx.AsyncClient
    monkeypatch.setattr(cv_import.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(config, "LLM_PROVIDER", "ollama")
    with TestClient(app) as client:
        r = client.post("/api/me/import", files={"file": ("cv.pdf", b"%PDF", "application/pdf")})
    assert r.status_code == 503
    gen = _attrs(spans()["llm-zuordnung-de"])
    assert gen.get("langfuse.observation.level") == "ERROR"
    assert "503" in gen.get("langfuse.observation.status_message", "")


def test_disabled_without_keys(monkeypatch):
    monkeypatch.setattr(tracing, "_client", None)
    monkeypatch.setattr(config, "LANGFUSE_PUBLIC_KEY", "")
    tracing.init()
    assert not tracing.enabled()
    with tracing.observation("x") as obs:
        obs.update(output="egal")

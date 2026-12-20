"""Langfuse-Tracing für den Lebenslauf-Import (optional).

Aktiv nur, wenn ``LANGFUSE_PUBLIC_KEY`` und ``LANGFUSE_SECRET_KEY`` gesetzt sind.
Ohne Keys sind alle Funktionen hier wirkungslos, der Service läuft unverändert.

Ein Import ergibt einen Trace mit
- Span ``text-extraktion`` (Aufruf des Text-Extraktors),
- Generation je LLM-Aufruf (Modell, Prompt, Antwort, Tokens, Dauer),
- Span ``nachbearbeitung``.

``LANGFUSE_CAPTURE_CONTENT=false`` schickt keine Inhalte (Lebenslauftext, Prompts,
Antworten) an Langfuse, sondern nur Ablauf, Dauer, Modell, Tokens und Fehler.
"""

import logging
from contextlib import contextmanager
from typing import Any, Iterator

from fastapi import HTTPException

from . import config

log = logging.getLogger("profile-service.tracing")

_client: Any = None


def enabled() -> bool:
    return _client is not None


def init() -> None:
    """Langfuse-Client anlegen, falls Keys konfiguriert sind."""
    global _client
    if _client is not None or not (config.LANGFUSE_PUBLIC_KEY and config.LANGFUSE_SECRET_KEY):
        return
    try:
        from langfuse import Langfuse

        _client = Langfuse(
            public_key=config.LANGFUSE_PUBLIC_KEY,
            secret_key=config.LANGFUSE_SECRET_KEY,
            base_url=config.LANGFUSE_BASE_URL,
            environment=config.LANGFUSE_ENVIRONMENT or None,
            release=config.SERVICE_VERSION,
        )
        log.info("Langfuse-Tracing aktiv: %s", config.LANGFUSE_BASE_URL)
    except Exception as exc:  # Tracing darf den Service nie am Start hindern
        log.warning("Langfuse-Tracing konnte nicht gestartet werden: %s", exc)
        _client = None


def shutdown() -> None:
    global _client
    if _client is None:
        return
    try:
        _client.shutdown()  # schickt noch offene Traces ab
    except Exception as exc:
        log.warning("Langfuse-Tracing: Fehler beim Beenden: %s", exc)
    _client = None


def content(value: Any) -> Any:
    """Inhalte nur mitschicken, wenn LANGFUSE_CAPTURE_CONTENT an ist."""
    return value if config.LANGFUSE_CAPTURE_CONTENT else None


class _NoOp:
    def update(self, **_kwargs: Any) -> "_NoOp":
        return self


_NOOP = _NoOp()


@contextmanager
def observation(name: str, as_type: str = "span", **kwargs: Any) -> Iterator[Any]:
    """Span oder Generation öffnen. Fehler (HTTPException) werden am Span vermerkt."""
    if _client is None:
        yield _NOOP
        return
    with _client.start_as_current_observation(name=name, as_type=as_type, **kwargs) as obs:
        try:
            yield obs
        except HTTPException as exc:
            obs.update(level="ERROR", status_message=f"{exc.status_code}: {exc.detail}")
            raise
        except Exception as exc:
            obs.update(level="ERROR", status_message=f"{type(exc).__name__}: {exc}")
            raise


@contextmanager
def trace(name: str, user_id: str, tags: list[str] | None = None, **kwargs: Any) -> Iterator[Any]:
    """Wurzel eines Traces: setzt Trace-Name, Benutzer und Tags für alle Spans darunter."""
    if _client is None:
        yield _NOOP
        return
    from langfuse import propagate_attributes

    with observation(name, **kwargs) as obs, propagate_attributes(trace_name=name, user_id=user_id, tags=tags):
        yield obs

"""Anfragen an das konfigurierte LLM, unabhängig vom Zweck.

``ollama`` spricht die eigene API von Ollama, alles andere die OpenAI-kompatible Schnittstelle.
"""

import json
import logging
import re
from typing import Any

import httpx
from fastapi import HTTPException

from . import config, llm_settings
from .llm_settings import LlmSettings

log = logging.getLogger("profile-service.llm")

# Modell zwischen zwei Tipp-Pausen im Speicher halten, Laden dauert ohne Grafikkarte lange
KEEP_ALIVE = "30m"

_THINK_RE = re.compile(r"<think>.*?</think>", re.S)
_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$")


def parse_json_answer(content: str) -> Any:
    """JSON aus der Antwort lesen; Denk-Blöcke und Markdown-Codezäune vorher entfernen."""
    text = _FENCE_RE.sub("", _THINK_RE.sub("", content or "").strip()).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # manche Modelle schreiben Text um das JSON herum
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            return json.loads(text[start:end + 1])
        raise


def chat_url(s: LlmSettings) -> str:
    return s.base_url.rstrip("/") + ("/api/chat" if s.provider == "ollama" else "/chat/completions")


def response_format(s: LlmSettings, name: str, schema: dict) -> dict:
    """``response_format`` für OpenAI-kompatible Server, leer wenn der Server es nicht kennt."""
    if s.response_format == "json_schema":
        return {"response_format": {"type": "json_schema", "json_schema": {"name": name, "strict": True, "schema": schema}}}
    if s.response_format == "json_object":
        return {"response_format": {"type": "json_object"}}
    return {}


def _text_request(s: LlmSettings, prompt: str, text: str, name: str, schema: dict, answers: int) -> dict:
    # Reicht für den Text und eine kurze Denkphase, begrenzt aber endlose Antworten
    max_tokens = 1024 + answers * len(text)
    payload: dict[str, Any] = {
        "model": s.model,
        "stream": False,
        "messages": [
            {"role": "system", "content": prompt},
            {"role": "user", "content": f"<text>{text}</text>"},
        ],
    }
    if s.provider != "ollama":
        return {**payload, "temperature": 0, "max_tokens": max_tokens, **response_format(s, name, schema)}
    payload["keep_alive"] = KEEP_ALIVE
    # gleiches num_ctx wie beim Import, sonst lädt Ollama das Modell jedes Mal neu
    payload["options"] = {"temperature": 0, "num_ctx": config.OLLAMA_NUM_CTX, "num_predict": max_tokens}
    if s.json_mode:
        payload["format"] = schema
    return payload


def _unreadable(name: str, reason: str) -> HTTPException:
    # Inhalt nicht loggen: es ist Text aus dem Profil
    log.warning("Antwort des Modells nicht lesbar (%s, %s)", name, reason)
    return HTTPException(502, "Die Antwort des Sprachmodells konnte nicht gelesen werden.")


async def _post(s: LlmSettings, payload: dict, name: str, timeout: float) -> httpx.Response:
    """Anfrage abschicken; Verbindungs- und Serverfehler werden zu Meldungen für die Oberfläche."""
    url = chat_url(s)
    try:
        async with llm_settings.client(s, timeout) as client:
            resp = await client.post(url, json=payload, headers=llm_settings.headers(s))
    except httpx.TimeoutException:
        raise HTTPException(504, "Das Sprachmodell antwortet zu langsam.")
    except httpx.HTTPError as exc:
        log.warning("LLM-Server %s nicht erreichbar: %s", url, exc)
        if llm_settings.is_certificate_error(exc):
            raise HTTPException(503, "Das Zertifikat des Sprachmodell-Servers wird nicht anerkannt.")
        if isinstance(exc, (httpx.ReadError, httpx.RemoteProtocolError)):
            raise HTTPException(503, "Das Sprachmodell hat die Verbindung abgebrochen.")
        raise HTTPException(503, "Das Sprachmodell ist nicht erreichbar.")
    if resp.status_code in (401, 403):
        log.warning("LLM-Server lehnt den Zugriff ab (%s), LLM_API_KEY prüfen", resp.status_code)
        raise HTTPException(503, "Das Sprachmodell lehnt den Zugriff ab.")
    if resp.status_code >= 400:
        log.warning("LLM-Server-Fehler %s (%s): %.300s", resp.status_code, name, resp.text)
        if resp.status_code == 429:
            raise HTTPException(503, "Das Sprachmodell ist gerade ausgelastet.")
        raise HTTPException(503, "Das Sprachmodell hat einen Fehler gemeldet.")
    return resp


def _read_answer(s: LlmSettings, resp: httpx.Response, name: str) -> dict:
    try:
        body = resp.json()
        message = body["message"] if s.provider == "ollama" else body["choices"][0]["message"]
        answer = parse_json_answer(message["content"])
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise _unreadable(name, type(exc).__name__)
    if not isinstance(answer, dict):
        raise _unreadable(name, "kein Objekt")
    return answer


async def ask_json(s: LlmSettings, prompt: str, text: str, *, name: str, schema: dict, timeout: float, answers: int = 1) -> dict:
    """Text an das LLM geben und ein JSON-Objekt nach ``schema`` zurückbekommen.

    ``answers``: so oft kommt der Text in der Antwort vor, z. B. in mehreren Fassungen.
    Nicht jeder Server erzwingt das Schema: Felder können fehlen oder einen falschen Typ haben.
    """
    if not s.model:
        raise HTTPException(503, "Kein Modell konfiguriert.")
    resp = await _post(s, _text_request(s, prompt, text, name, schema, answers), name, timeout)
    return _read_answer(s, resp, name)


async def ask_plain(s: LlmSettings, prompt: str, *, name: str, timeout: float) -> str:
    """Eine Anweisung ans LLM, Antwort als einfacher Text ohne JSON."""
    if not s.model:
        raise HTTPException(503, "Kein Modell konfiguriert.")
    payload: dict[str, Any] = {"model": s.model, "stream": False, "messages": [{"role": "user", "content": prompt}]}
    max_tokens = 1024 + 2 * len(prompt)
    if s.provider == "ollama":
        payload |= {"keep_alive": KEEP_ALIVE, "options": {"temperature": 0, "num_ctx": config.OLLAMA_NUM_CTX, "num_predict": max_tokens}}
    else:
        payload |= {"temperature": 0, "max_tokens": min(max_tokens, config.LLM_MAX_TOKENS)}
    resp = await _post(s, payload, name, timeout)
    try:
        body = resp.json()
        message = body["message"] if s.provider == "ollama" else body["choices"][0]["message"]
        return _THINK_RE.sub("", message["content"] or "").strip()
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise _unreadable(name, type(exc).__name__)


async def ask_text(s: LlmSettings, prompt: str, text: str, *, name: str, schema: dict, timeout: float) -> str:
    """Wie ``ask_json``, liefert das eine Textfeld aus ``schema``."""
    [key] = schema["required"]
    answer = (await ask_json(s, prompt, text, name=name, schema=schema, timeout=timeout)).get(key)
    if not isinstance(answer, str):
        raise _unreadable(name, f"{key} fehlt")
    return answer

"""LLM-Anbindung für den Lebenslauf-Import: Text eines Lebenslaufs -> Rohdaten je Sprachfassung.

Standard ist ``ollama`` (lokales Modell, die Daten verlassen den Rechner nicht). ``openai``
spricht jeden LLM-Server mit OpenAI-kompatibler Schnittstelle an (LM Studio, vLLM, llama.cpp,
LocalAI, Ollama ...), so lässt sich ein beliebiges lokales oder im eigenen Netz betriebenes
Modell anschließen. Weitere Anbieter lassen sich als eigene Funktion mit derselben Signatur
wie ``_ask_ollama`` in ``PROVIDERS`` ergänzen.
"""

import json
import logging
from typing import Any, Awaitable, Callable

import httpx
from fastapi import HTTPException

from . import config, llm, llm_settings, tracing
from .cv_schema import CV_SCHEMA, single_language_prompt
from .llm_settings import LlmSettings
from .profiles import LANGUAGES

log = logging.getLogger("profile-service.import")


# ---------------------------------------------------------------- Gemeinsames


def _generation(s: LlmSettings, lang: str, parameters: dict) -> Any:
    """Ein LLM-Aufruf im Tracing."""
    return tracing.observation(
        f"llm-zuordnung-{lang}",
        as_type="generation",
        model=s.model,
        model_parameters=parameters,
        metadata={"provider": s.provider, "baseUrl": s.base_url, "language": lang},
    )


def _messages(system: str, text: str) -> list[dict]:
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": f"<lebenslauf>\n{text}\n</lebenslauf>"},
    ]


async def _post(client: httpx.AsyncClient, s: LlmSettings, payload: dict, *, timeout_setting: str, unreachable: str) -> httpx.Response:
    url = llm.chat_url(s)
    try:
        return await client.post(url, json=payload, headers=llm_settings.headers(s))
    except httpx.TimeoutException:
        raise HTTPException(504, f"Das lokale Modell hat zu lange gebraucht. Bitte erneut versuchen oder {timeout_setting} erhöhen.")
    except httpx.HTTPError as exc:
        log.error("LLM-Server %s nicht erreichbar: %s", url, exc)
        raise HTTPException(502, unreachable)


def _usage(counts: dict, input_key: str, output_key: str) -> dict | None:
    """Verbrauchte Tokens für das Tracing, soweit der Server sie nennt."""
    names = {"input": input_key, "output": output_key}
    return {name: counts[key] for name, key in names.items() if isinstance(counts.get(key), int)} or None


def _read_cv(content: str, parse: Callable[[str], Any]) -> dict:
    try:
        data = parse(content)
    except json.JSONDecodeError:
        log.error("LLM-Antwort war kein JSON: %.200s", content)
        raise HTTPException(502, "Die Antwort des lokalen Modells konnte nicht gelesen werden.")
    if not isinstance(data, dict):
        raise HTTPException(502, "Die Antwort des lokalen Modells hatte ein unerwartetes Format.")
    return data


# ---------------------------------------------------------------- Ollama


async def _ask_ollama(client: httpx.AsyncClient, s: LlmSettings, text: str, lang: str) -> dict:
    options = {"temperature": 0, "num_ctx": config.OLLAMA_NUM_CTX}
    payload: dict = {
        "model": s.model,
        "stream": False,
        "options": options,
        "messages": _messages(single_language_prompt(lang), text),
    }
    if s.json_mode:
        payload["format"] = CV_SCHEMA
    with _generation(s, lang, options) as generation:
        generation.update(input=tracing.content(payload["messages"]))
        resp = await _post(
            client, s, payload, timeout_setting="OLLAMA_TIMEOUT",
            unreachable="Das lokale Modell (Ollama) ist nicht erreichbar. Bitte OLLAMA_URL prüfen.",
        )
        if resp.status_code == 404:
            raise HTTPException(503, f"Das Modell „{s.model}“ ist auf dem Ollama-Server nicht vorhanden. Bitte warten, bis der Download fertig ist, oder OLLAMA_MODEL auf ein vorhandenes Modell setzen.")
        if resp.status_code >= 400:
            log.error("Ollama-Fehler %s: %.300s", resp.status_code, resp.text)
            raise HTTPException(502, "Das lokale Modell hat einen Fehler gemeldet.")
        body = resp.json()
        content = (body.get("message") or {}).get("content", "")
        duration = body.get("total_duration")
        generation.update(
            output=tracing.content(content),
            usage_details=_usage(body, "prompt_eval_count", "eval_count"),
            metadata={"totalDurationMs": round(duration / 1e6)} if isinstance(duration, int) else None,
        )
        return _read_cv(content, json.loads)


# ---------------------------------------------------------------- OpenAI-kompatibler Server


def _check_openai_status(resp: httpx.Response, s: LlmSettings, format_requested: bool) -> None:
    if resp.status_code in (401, 403):
        raise HTTPException(503, "Der LLM-Server lehnt den Zugriff ab. Bitte den API-Schlüssel (LLM_API_KEY) prüfen.")
    if resp.status_code == 404:
        log.error("LLM-Server 404 für %s: %.300s", llm.chat_url(s), resp.text)
        raise HTTPException(503, f"Der LLM-Server kennt das Modell „{s.model}“ oder den Pfad /chat/completions nicht. Bitte LLM_MODEL und LLM_BASE_URL (mit /v1) prüfen.")
    if resp.status_code >= 400:
        log.error("LLM-Server-Fehler %s: %.300s", resp.status_code, resp.text)
        hint = " Falls der Server kein response_format kennt: LLM_RESPONSE_FORMAT=none setzen." if resp.status_code in (400, 422) and format_requested else ""
        raise HTTPException(502, "Der LLM-Server hat einen Fehler gemeldet." + hint)


async def _ask_openai(client: httpx.AsyncClient, s: LlmSettings, text: str, lang: str) -> dict:
    system = single_language_prompt(lang)
    if s.response_format != "json_schema":
        # ohne Schema-Zwang bekommt das Modell das Schema als Text
        system += "\n\nDas JSON folgt genau diesem JSON-Schema:\n" + json.dumps(CV_SCHEMA, ensure_ascii=False)
    limits = {"temperature": 0, "max_tokens": config.LLM_MAX_TOKENS}
    response_format = llm.response_format(s, "lebenslauf", CV_SCHEMA)
    payload = {"model": s.model, **limits, "stream": False, "messages": _messages(system, text), **response_format}
    with _generation(s, lang, {**limits, "response_format": s.response_format}) as generation:
        generation.update(input=tracing.content(payload["messages"]))
        resp = await _post(
            client, s, payload, timeout_setting="LLM_TIMEOUT",
            unreachable="Der LLM-Server ist nicht erreichbar. Bitte LLM_BASE_URL prüfen und ob der Server läuft.",
        )
        _check_openai_status(resp, s, bool(response_format))
        try:
            body = resp.json()
            choice = (body.get("choices") or [{}])[0]
            content = (choice.get("message") or {}).get("content") or ""
        except (ValueError, AttributeError, IndexError):
            raise HTTPException(502, "Die Antwort des LLM-Servers hatte ein unerwartetes Format.")
        finish_reason = choice.get("finish_reason")
        generation.update(
            model=body.get("model") or s.model,
            output=tracing.content(content),
            usage_details=_usage(body.get("usage") or {}, "prompt_tokens", "completion_tokens"),
            metadata={"finishReason": finish_reason},
        )
        if finish_reason == "length":
            raise HTTPException(422, "Die Antwort des Modells wurde abgeschnitten. Bitte LLM_MAX_TOKENS erhöhen.")
        return _read_cv(content, llm.parse_json_answer)


# ---------------------------------------------------------------- Auswahl

PROVIDERS: dict[str, Callable[[httpx.AsyncClient, LlmSettings, str, str], Awaitable[dict]]] = {
    "ollama": _ask_ollama,
    "openai": _ask_openai,
}


async def extract_cv(text: str, s: LlmSettings) -> dict:
    """Beide Sprachfassungen als Rohdaten: {de, en}."""
    ask = PROVIDERS.get(s.provider)
    if ask is None:
        raise HTTPException(503, f"Unbekannter LLM_PROVIDER „{s.provider}“.")
    if s.provider == "openai" and not s.model:
        raise HTTPException(503, "Kein Modell konfiguriert: Bitte LLM_MODEL setzen.")
    # Kleine lokale Modelle arbeiten zuverlässiger mit einer Sprache pro Durchgang
    async with llm_settings.client(s, llm_settings.patient_timeout(s)) as client:
        return {lang: await ask(client, s, text, lang) for lang in LANGUAGES}

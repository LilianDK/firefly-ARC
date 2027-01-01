"""LLM-Anbindung für den Lebenslauf-Import: Text eines Lebenslaufs -> Rohdaten je Sprachfassung.

Standard ist ``ollama`` (lokales Modell, die Daten verlassen den Rechner nicht). ``openai``
spricht jeden LLM-Server mit OpenAI-kompatibler Schnittstelle an (LM Studio, vLLM, llama.cpp,
LocalAI, Ollama ...), so lässt sich ein beliebiges lokales oder im eigenen Netz betriebenes
Modell anschließen. Weitere Anbieter lassen sich als eigene Funktion mit derselben Signatur
wie ``_ask_ollama`` in ``PROVIDERS`` ergänzen.
"""

import asyncio
import json
import logging
import time
from typing import Any, Awaitable, Callable

import httpx
from fastapi import HTTPException

from . import config, llm, llm_settings, tracing
from .cv_schema import CV_SCHEMA, single_language_prompt
from .json_schema import obj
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

# Bricht der Server die Anfrage für den ganzen Lebenslauf ab, geht es mit mehreren kürzeren Antworten weiter
SECTION_GROUPS = (
    ("personal", "languages", "digitalSkills", "misc"),
    ("work",),
    ("education", "certificates", "memberships"),
    ("projects", "publications", "conferences"),
)


class Interrupted(HTTPException):
    """Der LLM-Server oder ein Proxy davor hat die Anfrage abgebrochen. Eine kürzere kann trotzdem gelingen."""


def _check_openai_status(status: int, body: str, s: LlmSettings, format_requested: bool, seconds: float) -> None:
    if status < 400:
        return
    log.error("LLM-Server-Fehler %s nach %.0f s für %s: %.300s", status, seconds, llm.chat_url(s), body)
    if status in (401, 403):
        raise HTTPException(503, "Der LLM-Server lehnt den Zugriff ab. Bitte den API-Schlüssel (LLM_API_KEY) prüfen.")
    if status == 404:
        raise HTTPException(503, f"Der LLM-Server kennt das Modell „{s.model}“ oder den Pfad /chat/completions nicht. Bitte LLM_MODEL und LLM_BASE_URL (mit /v1) prüfen.")
    if status == 429:
        raise HTTPException(503, "Der LLM-Server ist ausgelastet (Fehler 429). Bitte später erneut versuchen.")
    if status == 408 or status >= 500:
        raise Interrupted(502, f"Der LLM-Server hat die Anfrage nach {seconds:.0f} Sekunden mit Fehler {status} abgebrochen.")
    if "context length" in body or "context_length" in body:
        raise HTTPException(502, f"Der Lebenslauf ist zu lang für das Modell (Fehler {status}). Bitte LLM_MAX_TOKENS verringern oder ein Modell mit größerem Kontext wählen.")
    hint = " Falls der Server kein response_format kennt: LLM_RESPONSE_FORMAT=none setzen." if status in (400, 422) and format_requested else ""
    raise HTTPException(502, f"Der LLM-Server hat einen Fehler gemeldet (Fehler {status})." + hint)


async def _read_stream(resp: httpx.Response) -> dict:
    """Gestreamte Antwort zu einer gewöhnlichen zusammensetzen."""
    parts: list[str] = []
    result: dict = {}
    finish_reason, done = None, False
    async for line in resp.aiter_lines():
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if data == "[DONE]":
            done = True
            break
        chunk = json.loads(data)
        if chunk.get("error"):
            log.error("LLM-Server-Fehler in der Antwort: %.300s", data)
            raise Interrupted(502, "Der LLM-Server hat die Antwort mit einem Fehler abgebrochen.")
        result.update({key: chunk[key] for key in ("model", "usage") if chunk.get(key)})
        for choice in chunk.get("choices") or []:
            parts.append((choice.get("delta") or {}).get("content") or "")
            finish_reason = choice.get("finish_reason") or finish_reason
    if not done and not finish_reason:
        raise Interrupted(502, "Der LLM-Server hat die Antwort vorzeitig beendet.")
    return {**result, "choices": [{"message": {"content": "".join(parts)}, "finish_reason": finish_reason}]}


async def _post_openai(client: httpx.AsyncClient, s: LlmSettings, payload: dict) -> dict:
    """Antwort als Stream holen: Proxys brechen Verbindungen ab, auf denen lange nichts ankommt."""
    started = time.monotonic()
    connected = False
    try:
        async with client.stream("POST", llm.chat_url(s), json=payload, headers=llm_settings.headers(s)) as resp:
            connected = True
            if resp.status_code >= 400:
                body = (await resp.aread()).decode(errors="replace")
                _check_openai_status(resp.status_code, body, s, "response_format" in payload, time.monotonic() - started)
            if "text/event-stream" in resp.headers.get("content-type", ""):
                return await _read_stream(resp)
            await resp.aread()   # Server ohne Streaming
            return resp.json()
    except httpx.TimeoutException:
        raise HTTPException(504, "Das lokale Modell hat zu lange gebraucht. Bitte erneut versuchen oder LLM_TIMEOUT erhöhen.")
    except httpx.HTTPError as exc:
        seconds = time.monotonic() - started
        log.error("Verbindung zum LLM-Server %s nach %.0f s fehlgeschlagen: %s %s", llm.chat_url(s), seconds, type(exc).__name__, exc)
        if connected or isinstance(exc, (httpx.ReadError, httpx.RemoteProtocolError)):
            raise Interrupted(502, f"Der LLM-Server hat die Verbindung nach {seconds:.0f} Sekunden abgebrochen.")
        raise HTTPException(502, "Der LLM-Server ist nicht erreichbar. Bitte LLM_BASE_URL prüfen und ob der Server läuft.")


async def _ask_openai(client: httpx.AsyncClient, s: LlmSettings, text: str, lang: str) -> dict:
    try:
        return await _ask_sections(client, s, text, lang)
    except Interrupted as exc:
        log.warning("Import (%s) in Abschnitten wiederholen: %s", lang, exc.detail)
    parts = await asyncio.gather(*(_ask_sections(client, s, text, lang, group) for group in SECTION_GROUPS))
    return {key: value for part in parts for key, value in part.items()}


async def _ask_sections(client: httpx.AsyncClient, s: LlmSettings, text: str, lang: str, sections: tuple[str, ...] = ()) -> dict:
    """Den ganzen Lebenslauf oder nur einzelne Abschnitte zuordnen lassen."""
    system, schema = single_language_prompt(lang), CV_SCHEMA
    if sections:
        schema = obj({key: CV_SCHEMA["properties"][key] for key in sections})
        system += f"\n\nFülle diesmal nur diese Abschnitte, das JSON-Objekt hat genau diese Schlüssel: {', '.join(sections)}. Inhalte, die in andere Abschnitte gehören, lässt du weg."
    if s.response_format != "json_schema":
        # ohne Schema-Zwang bekommt das Modell das Schema als Text
        system += "\n\nDas JSON folgt genau diesem JSON-Schema:\n" + json.dumps(schema, ensure_ascii=False)
    limits = {"temperature": 0, "max_tokens": config.LLM_MAX_TOKENS}
    payload = {"model": s.model, **limits, "stream": True, "messages": _messages(system, text), **llm.response_format(s, "lebenslauf", schema)}
    if tracing.enabled():
        payload["stream_options"] = {"include_usage": True}
    with _generation(s, lang, {**limits, "response_format": s.response_format}) as generation:
        generation.update(input=tracing.content(payload["messages"]))
        try:
            body = await _post_openai(client, s, payload)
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
        answer = _read_cv(content, llm.parse_json_answer)
    if not sections:
        return answer
    if isinstance(answer.get(lang), dict):   # noch einmal unter dem Sprachkürzel verpackt
        answer = answer[lang]
    return {key: answer[key] for key in sections if key in answer}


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

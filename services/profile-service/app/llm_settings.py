"""KI-Verbindung: welches Sprachmodell liest beim Import den Lebenslauf?

Die Werte aus der Umgebung (.env bzw. Helm-Values) sind der Standard. In der
Oberfläche lassen sie sich überschreiben; die Einstellung liegt dann in MongoDB
(Sammlung ``settings``, Dokument ``llm``) und gilt für alle Nutzer der Installation.
Der API-Schlüssel bleibt auf dem Server und wird nie an die Oberfläche zurückgegeben.
"""

import time
from dataclasses import dataclass
from typing import Any

import httpx
from fastapi import HTTPException

from . import config
from .db import database

DOC_ID = "llm"
PROVIDERS = ("ollama", "openai")


@dataclass(frozen=True)
class LlmSettings:
    provider: str          # "ollama" (eigene Ollama-API) oder "openai" (OpenAI-kompatibel)
    base_url: str          # Ollama: http://host:11434, OpenAI-kompatibel: …/v1
    model: str
    api_key: str = ""
    json_mode: bool = True  # Antwortformat erzwingen (response_format bzw. format bei Ollama)
    verify_tls: bool = True

    @property
    def response_format(self) -> str:
        """json_schema / json_object / none für OpenAI-kompatible Server."""
        if not self.json_mode:
            return "none"
        env = config.LLM_RESPONSE_FORMAT
        return env if env in ("json_schema", "json_object") else "json_schema"

    def public(self) -> dict:
        return {
            "provider": self.provider,
            "baseUrl": self.base_url,
            "model": self.model,
            "apiKeySet": bool(self.api_key),
            "jsonMode": self.json_mode,
            "verifyTls": self.verify_tls,
        }


def _provider(value: str) -> str:
    return "openai" if value in ("openai", "openai-compatible") else value


def defaults() -> LlmSettings:
    """Werte aus der Umgebung."""
    provider = _provider(config.LLM_PROVIDER)
    if provider == "ollama":
        return LlmSettings("ollama", config.OLLAMA_URL, config.OLLAMA_MODEL, config.LLM_API_KEY, True, config.LLM_VERIFY_TLS)
    return LlmSettings(
        provider, config.LLM_BASE_URL, config.LLM_MODEL, config.LLM_API_KEY,
        config.LLM_RESPONSE_FORMAT != "none", config.LLM_VERIFY_TLS,
    )


async def _saved_doc() -> dict | None:
    return await database.settings.find_one({"_id": DOC_ID})


def _from_doc(doc: dict) -> LlmSettings:
    base = defaults()
    return LlmSettings(
        provider=doc.get("provider") or base.provider,
        base_url=doc.get("baseUrl") or base.base_url,
        model=doc.get("model") or base.model,
        api_key=doc.get("apiKey", base.api_key) or "",
        json_mode=bool(doc.get("jsonMode", base.json_mode)),
        verify_tls=bool(doc.get("verifyTls", base.verify_tls)),
    )


# Der Import liest die Einstellung bei jedem Lauf; kurzer Zwischenspeicher reicht
_cache: tuple[float, dict | None] | None = None
_CACHE_SECONDS = 5


async def current() -> LlmSettings:
    settings, _ = await current_with_source()
    return settings


async def current_with_source() -> tuple[LlmSettings, bool]:
    """(Einstellung, in der Oberfläche gespeichert?)"""
    global _cache
    if _cache is None or time.monotonic() - _cache[0] >= _CACHE_SECONDS:
        _cache = (time.monotonic(), await _saved_doc())
    doc = _cache[1]
    return (_from_doc(doc), True) if doc else (defaults(), False)


def _invalidate() -> None:
    global _cache
    _cache = None


def _str(body: dict, key: str, limit: int = 500) -> str:
    value = body.get(key, "")
    if value is None:
        value = ""
    if not isinstance(value, str) or len(value) > limit:
        raise HTTPException(400, f"Ungültiger Wert für „{key}“")
    return value.strip()


def _bool(body: dict, key: str, fallback: bool) -> bool:
    value = body.get(key, fallback)
    if not isinstance(value, bool):
        raise HTTPException(400, f"„{key}“ muss true oder false sein")
    return value


async def from_body(body: Any) -> LlmSettings:
    """Formularwerte prüfen. Leerer API-Schlüssel = gespeicherten behalten."""
    if not isinstance(body, dict):
        raise HTTPException(400, "Einstellung muss ein JSON-Objekt sein")
    stored = await current()
    provider = _provider(_str(body, "provider") or stored.provider)
    if provider not in PROVIDERS:
        raise HTTPException(400, f"Unbekannte Vorlage „{provider}“")
    base_url = _str(body, "baseUrl")
    if not base_url.startswith(("http://", "https://")):
        raise HTTPException(400, "Die Adresse muss mit http:// oder https:// beginnen.")
    model = _str(body, "model", 200)
    if not model:
        raise HTTPException(400, "Bitte ein Modell angeben.")
    api_key = _str(body, "apiKey", 2000)
    if body.get("clearApiKey") is True:
        api_key = ""
    elif not api_key:
        api_key = stored.api_key
    return LlmSettings(
        provider=provider,
        base_url=base_url.rstrip("/"),
        model=model,
        api_key=api_key,
        json_mode=_bool(body, "jsonMode", stored.json_mode),
        verify_tls=_bool(body, "verifyTls", stored.verify_tls),
    )


async def save(settings: LlmSettings, user: str) -> None:
    doc = {
        "provider": settings.provider,
        "baseUrl": settings.base_url,
        "model": settings.model,
        "apiKey": settings.api_key,
        "jsonMode": settings.json_mode,
        "verifyTls": settings.verify_tls,
        "updatedBy": user,
        "updatedAt": time.time(),
    }
    await database.settings.replace_one({"_id": DOC_ID}, doc, upsert=True)
    _invalidate()


async def reset() -> None:
    """Zurück zu den Werten aus der Umgebung (.env)."""
    await database.settings.delete_one({"_id": DOC_ID})
    _invalidate()


def headers(settings: LlmSettings) -> dict:
    return {"Authorization": f"Bearer {settings.api_key}"} if settings.api_key else {}


def client(settings: LlmSettings, timeout: float) -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=timeout, verify=settings.verify_tls)


async def check(settings: LlmSettings) -> dict:
    """Ist der Server erreichbar und kennt er das Modell? Nur Modellliste, keine Anfrage ans Modell."""
    url = settings.base_url.rstrip("/") + ("/api/tags" if settings.provider == "ollama" else "/models")
    try:
        async with client(settings, 15) as c:
            resp = await c.get(url, headers=headers(settings))
    except httpx.ConnectError as exc:
        text = str(exc)
        if "CERTIFICATE_VERIFY_FAILED" in text or "certificate" in text.lower():
            return {"ok": False, "message": "Das Zertifikat des Servers wird nicht anerkannt. Bei selbstsignierten Zertifikaten „Zertifikat prüfen“ abschalten."}
        return {"ok": False, "message": f"Server unter {settings.base_url} nicht erreichbar."}
    except httpx.TimeoutException:
        return {"ok": False, "message": f"Server unter {settings.base_url} antwortet nicht."}
    except httpx.HTTPError as exc:
        return {"ok": False, "message": f"Verbindung fehlgeschlagen: {type(exc).__name__}"}
    if resp.status_code in (401, 403):
        return {"ok": False, "message": "Der Server lehnt den Zugriff ab. Bitte API-Schlüssel prüfen."}
    if resp.status_code == 404:
        hint = "ohne /v1" if settings.provider == "ollama" else "mit /v1 am Ende"
        return {"ok": False, "message": f"Unter dieser Adresse gibt es keine Modellliste. Adresse prüfen ({hint})."}
    if resp.status_code >= 400:
        return {"ok": False, "message": f"Der Server meldet Fehler {resp.status_code}."}
    try:
        body = resp.json()
        if settings.provider == "ollama":
            models = [m.get("name") or m.get("model") for m in body.get("models") or []]
        else:
            models = [m.get("id") for m in body.get("data") or []]
        models = sorted({m for m in models if isinstance(m, str) and m})
    except (ValueError, AttributeError):
        return {"ok": False, "message": "Die Antwort des Servers ist keine gültige Modellliste."}
    known = settings.model in models or (settings.provider == "ollama" and f"{settings.model}:latest" in models)
    if models and not known:
        return {"ok": False, "models": models, "message": f"Server erreichbar, aber das Modell „{settings.model}“ fehlt dort."}
    return {"ok": True, "models": models, "message": f"LLM {settings.model} erreichbar."}


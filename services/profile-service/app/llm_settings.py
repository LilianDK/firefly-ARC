"""KI-Verbindung: welches Sprachmodell liest beim Import den Lebenslauf?

Die Werte kommen ausschließlich aus der Umgebung: im Cluster aus dem Argo-CD-Manifest
(Helm-Values ``llm.*``, API-Schlüssel aus dem Secret), lokal aus der .env.
"""

from dataclasses import dataclass

import httpx

from . import config


@dataclass(frozen=True)
class LlmSettings:
    provider: str          # "ollama" (eigene Ollama-API) oder "openai" (OpenAI-kompatibel)
    base_url: str          # Ollama: http://host:11434, OpenAI-kompatibel: …/v1
    model: str  # Name des Modells
    api_key: str = ""  # Schlüssel für den Zugang, leer = ohne
    json_mode: bool = True  # Antwortformat erzwingen (response_format bzw. format bei Ollama)
    verify_tls: bool = True  # Zertifikat des Servers prüfen

    @property
    def response_format(self) -> str:
        """json_schema / json_object / none für OpenAI-kompatible Server."""
        if not self.json_mode:
            return "none"
        env = config.LLM_RESPONSE_FORMAT
        return env if env in ("json_schema", "json_object") else "json_schema"


def _provider(value: str) -> str:
    return "openai" if value in ("openai", "openai-compatible") else value


def current() -> LlmSettings:
    """Werte aus der Umgebung."""
    provider = _provider(config.LLM_PROVIDER)
    if provider == "ollama":
        return LlmSettings("ollama", config.OLLAMA_URL, config.OLLAMA_MODEL, config.LLM_API_KEY, True, config.LLM_VERIFY_TLS)
    return LlmSettings(
        provider, config.LLM_BASE_URL, config.LLM_MODEL, config.LLM_API_KEY,
        config.LLM_RESPONSE_FORMAT != "none", config.LLM_VERIFY_TLS,
    )


def headers(settings: LlmSettings) -> dict:
    return {"Authorization": f"Bearer {settings.api_key}"} if settings.api_key else {}


def client(settings: LlmSettings, timeout: float) -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=timeout, verify=settings.verify_tls)


def patient_timeout(settings: LlmSettings) -> float:
    """Sekunden für Anfragen, auf die jemand bewusst wartet (Import, Übersetzung)."""
    return config.OLLAMA_TIMEOUT if settings.provider == "ollama" else config.LLM_TIMEOUT


def is_certificate_error(exc: Exception) -> bool:
    return "certificate" in str(exc).lower()


async def check(settings: LlmSettings) -> dict:
    """Ist der Server erreichbar und kennt er das Modell? Nur Modellliste, keine Anfrage ans Modell."""
    url = settings.base_url.rstrip("/") + ("/api/tags" if settings.provider == "ollama" else "/models")
    try:
        async with client(settings, 15) as c:
            resp = await c.get(url, headers=headers(settings))
    except httpx.ConnectError as exc:
        if is_certificate_error(exc):
            return {"ok": False, "message": "Das Zertifikat des Servers wird nicht anerkannt. Bei selbstsignierten Zertifikaten LLM_VERIFY_TLS=false setzen (im Chart llm.verifyTls)."}
        return {"ok": False, "message": f"Server unter {settings.base_url} nicht erreichbar."}
    except httpx.TimeoutException:
        return {"ok": False, "message": f"Server unter {settings.base_url} antwortet nicht."}
    except httpx.HTTPError as exc:
        return {"ok": False, "message": f"Verbindung fehlgeschlagen: {type(exc).__name__}"}
    if resp.status_code in (401, 403):
        return {"ok": False, "message": "Der Server lehnt den Zugriff ab. Bitte API-Schlüssel (LLM_API_KEY) prüfen."}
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


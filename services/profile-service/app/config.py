import os


def _enabled(name: str) -> bool:
    """Schalter, der ohne Angabe an ist."""
    return os.getenv(name, "true").strip().lower() not in ("0", "false", "no", "nein", "off")


MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
MONGODB_DB = os.getenv("MONGODB_DB", "firefly_arc")
# Kommagetrennte Liste erlaubter Browser-Ursprünge (nur nötig, wenn das Frontend
# nicht über denselben Host/Port wie die API ausgeliefert wird)
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
# Optional: Frontend direkt aus dem Service ausliefern (lokaler Betrieb ohne Docker)
STATIC_DIR = os.getenv("STATIC_DIR", "")

# Wer ist angemeldet? Später setzt ein Login-Proxy (z. B. OIDC/Keycloak) diesen Header.
USER_HEADER = os.getenv("USER_HEADER", "X-User-Id")
# Solange es keinen Login gibt: dieser Mitarbeiter wird verwendet, wenn der Header fehlt.
# Leer setzen, sobald ein Login davor sitzt, dann ist der Header Pflicht.
DEFAULT_USER_ID = os.getenv("DEFAULT_USER_ID", "mitarbeiter")

# App-Portal im internen Netz, z. B. http://app-portal. Gesetzt = Kennung und Rolle kommen aus der
# Anmeldung am Portal, USER_HEADER und DEFAULT_USER_ID gelten dann nicht (siehe auth.py).
PORTAL_URL = os.getenv("PORTAL_URL", "").strip().rstrip("/")
# Anmeldeseite des Portals, wie der Browser sie erreicht
PORTAL_LOGIN_URL = os.getenv("PORTAL_LOGIN_URL", "/login").strip()

# Initial Load (Lebenslauf importieren)
EXTRACTOR_URL = os.getenv("EXTRACTOR_URL", "http://localhost:8001").rstrip("/")
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "15"))
# Welches LLM ordnet den Text den Feldern zu?
# "ollama": lokales Modell über Ollama (Standard, Daten bleiben im Haus)
# "openai": beliebiger LLM-Server mit OpenAI-kompatibler Schnittstelle (/v1/chat/completions),
#           z. B. LM Studio, vLLM, llama.cpp-Server, LocalAI, Ollama, auch ein LLM im eigenen Netz
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama").strip().lower()
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
OLLAMA_NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "16384"))
# Sekunden je Sprachdurchgang; ohne Grafikkarte braucht ein 7B-Modell mehrere Minuten
OLLAMA_TIMEOUT = float(os.getenv("OLLAMA_TIMEOUT", "600"))
# OpenAI-kompatibler Server (LLM_PROVIDER=openai)
# Basis-URL inkl. /v1, z. B. LM Studio http://host.docker.internal:1234/v1, vLLM http://vllm:8000/v1
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "http://localhost:1234/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "")
# Nur falls der Server einen Schlüssel verlangt (lokale Server meist nicht)
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "600"))
LLM_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "8192"))
# Wie das JSON erzwungen wird: "json_schema" (Standard, LM Studio, vLLM, llama.cpp, Ollama),
# "json_object" (nur gültiges JSON) oder "none" (Server kennt response_format nicht)
LLM_RESPONSE_FORMAT = os.getenv("LLM_RESPONSE_FORMAT", "json_schema").strip().lower()
# Zertifikat des LLM-Servers prüfen (false nur bei selbstsignierten Zertifikaten im eigenen Netz)
LLM_VERIFY_TLS = _enabled("LLM_VERIFY_TLS")
# Live-Korrekturvorschläge: so viele Sekunden darf eine Prüfung dauern (gilt für beide Anbieter)
PROOFREAD_TIMEOUT = float(os.getenv("PROOFREAD_TIMEOUT", "90"))

# Frühere eigenständige hornet-Anwendung: Von dort werden die Projektreferenzen einmalig übernommen
# (siehe hornet/takeover.py). Leer = keine Übernahme
HORNET_URL = os.getenv("HORNET_URL", "").strip().rstrip("/")
HORNET_TIMEOUT = float(os.getenv("HORNET_TIMEOUT", "10"))
HORNET_VERIFY_TLS = _enabled("HORNET_VERIFY_TLS")

SERVICE_VERSION = "0.7.0"

# Langfuse-Tracing (optional): aktiv, sobald beide Keys gesetzt sind
LANGFUSE_PUBLIC_KEY = os.getenv("LANGFUSE_PUBLIC_KEY", "")
LANGFUSE_SECRET_KEY = os.getenv("LANGFUSE_SECRET_KEY", "")
LANGFUSE_BASE_URL = os.getenv("LANGFUSE_BASE_URL") or os.getenv("LANGFUSE_HOST") or "http://localhost:3100"
LANGFUSE_ENVIRONMENT = os.getenv("LANGFUSE_ENVIRONMENT", "")
# false: keine Inhalte (Lebenslauftext, Prompts, Antworten) an Langfuse, nur Ablauf, Dauer, Tokens, Fehler
LANGFUSE_CAPTURE_CONTENT = _enabled("LANGFUSE_CAPTURE_CONTENT")

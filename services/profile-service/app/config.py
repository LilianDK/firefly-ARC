import os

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

# Initial Load (Lebenslauf importieren)
EXTRACTOR_URL = os.getenv("EXTRACTOR_URL", "http://localhost:8001")
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "15"))
# Welches LLM ordnet den Text den Feldern zu?
# "ollama": lokales Modell (Standard, Daten bleiben im Haus) | "anthropic": Claude über die API
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
OLLAMA_NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "16384"))
# Sekunden je Sprachdurchgang; ohne Grafikkarte braucht ein 7B-Modell mehrere Minuten
OLLAMA_TIMEOUT = float(os.getenv("OLLAMA_TIMEOUT", "600"))
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-opus-5-5")
ANTHROPIC_EFFORT = os.getenv("ANTHROPIC_EFFORT", "medium")

SERVICE_VERSION = "0.4.0"

# Langfuse-Tracing (optional): aktiv, sobald beide Keys gesetzt sind
LANGFUSE_PUBLIC_KEY = os.getenv("LANGFUSE_PUBLIC_KEY", "")
LANGFUSE_SECRET_KEY = os.getenv("LANGFUSE_SECRET_KEY", "")
LANGFUSE_BASE_URL = os.getenv("LANGFUSE_BASE_URL") or os.getenv("LANGFUSE_HOST") or "http://localhost:3100"
LANGFUSE_ENVIRONMENT = os.getenv("LANGFUSE_ENVIRONMENT", "")
# false: keine Inhalte (Lebenslauftext, Prompts, Antworten) an Langfuse, nur Ablauf, Dauer, Tokens, Fehler
LANGFUSE_CAPTURE_CONTENT = os.getenv("LANGFUSE_CAPTURE_CONTENT", "true").strip().lower() not in ("0", "false", "no", "nein", "off")

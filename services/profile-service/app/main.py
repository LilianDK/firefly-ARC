"""Profil-Service: jede Mitarbeiterin / jeder Mitarbeiter pflegt das eigene Profil
im Europass-Format, getrennt auf Deutsch und Englisch, gespeichert in MongoDB."""

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any

import httpx
from fastapi import Body, Depends, FastAPI, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pymongo import ReturnDocument
from pymongo.errors import PyMongoError

from . import config, cv_import, hornet, llm_settings, proofread, tracing
from .db import database

log = logging.getLogger("profile-service")

LANGUAGES = ("de", "en")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Beim Start per docker compose kann MongoDB noch hochfahren: mehrfach versuchen
    for attempt in range(1, 11):
        try:
            await database.connect(config.MONGODB_URI, config.MONGODB_DB)
            break
        except PyMongoError as exc:
            await database.close()
            if attempt == 10:
                raise
            log.warning("MongoDB noch nicht erreichbar (Versuch %s/10): %s", attempt, exc)
            await asyncio.sleep(3)
    tracing.init()
    yield
    tracing.shutdown()
    await database.close()


app = FastAPI(title="firefly-ARC Profil-Service", version=config.SERVICE_VERSION, lifespan=lifespan)

if config.CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.CORS_ORIGINS,
        allow_methods=["*"],
        allow_headers=["*"],
    )


def current_user(request: Request) -> str:
    """Ermittelt den angemeldeten Mitarbeiter.

    Heute: Header (Standard ``X-User-Id``) oder ``DEFAULT_USER_ID``.
    Später: ein Login-Proxy vor dem Service setzt den Header, ``DEFAULT_USER_ID`` wird geleert.
    """
    user = (request.headers.get(config.USER_HEADER) or config.DEFAULT_USER_ID or "").strip()
    if not user:
        raise HTTPException(401, "Nicht angemeldet")
    if len(user) > 200:
        raise HTTPException(400, "Ungültige Benutzerkennung")
    return user


def _check_keys(value: Any) -> None:
    """Keine MongoDB-Operatoren oder Punkt-Pfade als Feldnamen zulassen."""
    if isinstance(value, dict):
        for key, inner in value.items():
            if not isinstance(key, str) or key.startswith("$") or "." in key:
                raise HTTPException(400, f"Ungültiger Feldname: {key}")
            _check_keys(inner)
    elif isinstance(value, list):
        for inner in value:
            _check_keys(inner)


def clean(body: Any) -> dict:
    if not isinstance(body, dict):
        raise HTTPException(400, "Profil muss ein JSON-Objekt sein")
    doc = {}
    for lang in LANGUAGES:
        cv = body.get(lang) or {}
        if not isinstance(cv, dict):
            raise HTTPException(400, f"„{lang}“ muss ein JSON-Objekt sein")
        _check_keys(cv)
        doc[lang] = cv

    def has_name(cv: dict) -> bool:
        personal = cv.get("personal") if isinstance(cv.get("personal"), dict) else {}
        return bool(str(personal.get("firstName") or "").strip() or str(personal.get("lastName") or "").strip())

    if not any(has_name(doc[lang]) for lang in LANGUAGES):
        raise HTTPException(400, "Bitte mindestens Vor- oder Nachnamen angeben")
    return doc


def now_utc() -> datetime:
    # MongoDB speichert Millisekunden: gleich passend runden
    now = datetime.now(timezone.utc)
    return now.replace(microsecond=now.microsecond // 1000 * 1000)


def out(doc: dict) -> dict:
    result = {"ownerId": doc["ownerId"]}
    for lang in LANGUAGES:
        result[lang] = doc.get(lang) or {}
    for key in ("createdAt", "updatedAt"):
        if isinstance(doc.get(key), datetime):
            result[key] = doc[key].isoformat()
    return result


@app.get("/api/health")
async def health():
    await database.db.command("ping")
    return {"ok": True}


@app.get("/api/me")
async def get_my_profile(user: str = Depends(current_user)):
    """Das eigene Profil. 404, solange noch nichts gespeichert wurde."""
    doc = await database.profiles.find_one({"ownerId": user})
    if doc is None:
        raise HTTPException(404, "Noch kein Profil gespeichert")
    return out(doc)


@app.put("/api/me")
async def save_my_profile(body: Any = Body(...), user: str = Depends(current_user)):
    """Eigenes Profil anlegen oder vollständig ersetzen (beide Sprachen)."""
    now = now_utc()
    doc = await database.profiles.find_one_and_update(
        {"ownerId": user},
        {"$set": {**clean(body), "updatedAt": now}, "$setOnInsert": {"ownerId": user, "createdAt": now}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return out(doc)


@app.post("/api/me/import")
async def import_cv(file: UploadFile, user: str = Depends(current_user)):
    """Initial Load: Lebenslauf (PDF/Word) hochladen und als Profilentwurf zurückbekommen.

    Die Datei geht an den Text-Extraktor, der Text an das LLM. Gespeichert wird hier
    noch nichts: Die Oberfläche zeigt den Entwurf, gespeichert wird mit PUT /api/me.
    """
    limit = config.MAX_UPLOAD_MB * 1024 * 1024
    content = await file.read(limit + 1)
    if not content:
        raise HTTPException(400, "Die Datei ist leer.")
    if len(content) > limit:
        raise HTTPException(413, f"Die Datei ist zu groß (maximal {config.MAX_UPLOAD_MB} MB).")
    settings = await llm_settings.current()
    with tracing.trace(
        "lebenslauf-import",
        user_id=user,
        tags=["import", settings.provider],
        input=tracing.content({"filename": file.filename}),
        metadata={"bytes": len(content), "contentType": file.content_type, "llmProvider": settings.provider, "llmModel": settings.model},
    ) as span:
        text = await cv_import.extract_text(file.filename or "upload", content, file.content_type)
        log.info("Import für %s: %s Zeichen Text, LLM %s (%s)", user, len(text), settings.provider, settings.model)
        draft = await cv_import.map_cv_text(text, settings)
        span.update(output=tracing.content(draft), metadata={"characters": len(text)})
    return {**draft, "source": {"filename": file.filename, "characters": len(text)}}


# ---------------------------------------------------------------- Korrekturvorschläge


@app.post("/api/proofread")
async def proofread_text(request: Request, body: Any = Body(...), _user: str = Depends(current_user)):
    """Eine Zeile oder einen Satz prüfen: {text, lang} -> {corrections: [{start, end, original, replacement}]}.

    Bricht der Browser ab, weil weitergetippt wurde, endet auch die Anfrage an das LLM.
    Sonst rechnet ein Modell ohne Grafikkarte an längst überholten Texten weiter.
    """
    text = body.get("text") if isinstance(body, dict) else None
    lang = body.get("lang") if isinstance(body, dict) else None
    if lang not in LANGUAGES:
        raise HTTPException(400, "„lang“ muss de oder en sein")
    if not isinstance(text, str) or not text.strip() or len(text) > proofread.MAX_CHARS:
        raise HTTPException(400, f"„text“ muss 1 bis {proofread.MAX_CHARS} Zeichen haben")
    task = asyncio.create_task(proofread.proofread(text, lang, await llm_settings.current()))
    try:
        while not (await asyncio.wait({task}, timeout=0.5))[0]:
            if await request.is_disconnected():
                raise HTTPException(499, "Abgebrochen")
        return {"corrections": task.result()}
    finally:
        task.cancel()


# ---------------------------------------------------------------- Projekte aus hornet


@app.get("/api/hornet/projects")
async def search_hornet_projects(q: str = Query("", max_length=200), _user: str = Depends(current_user)):
    """Projekte in hornet suchen: {projects: [...], total}. Speichert nichts."""
    return await hornet.search(q)


@app.post("/api/hornet/projects/lookup")
async def lookup_hornet_projects(body: Any = Body(...), _user: str = Depends(current_user)):
    """Aktueller Stand verknüpfter Projekte: {ids: [...]} -> {projects: [...], missing: [...]}."""
    return await hornet.lookup(body.get("ids") if isinstance(body, dict) else None)


# ---------------------------------------------------------------- KI-Verbindung
# Gilt für alle Nutzer der Installation. Der API-Schlüssel verlässt den Server nie.


async def _llm_settings_out() -> dict:
    settings, saved = await llm_settings.current_with_source()
    return {**settings.public(), "source": "saved" if saved else "env", "defaults": llm_settings.defaults().public(),
            # Adresse des Ollama aus der Installation, für die Vorlage „Ollama“
            "ollamaUrl": config.OLLAMA_URL}


@app.get("/api/settings/llm")
async def get_llm_settings(_user: str = Depends(current_user)):
    return await _llm_settings_out()


@app.put("/api/settings/llm")
async def save_llm_settings(body: Any = Body(...), user: str = Depends(current_user)):
    """Speichern. Leerer apiKey = bisherigen Schlüssel behalten, clearApiKey: true = löschen."""
    settings = await llm_settings.from_body(body)
    await llm_settings.save(settings, user)
    log.info("KI-Verbindung geändert von %s: %s %s (%s)", user, settings.provider, settings.base_url, settings.model)
    return await _llm_settings_out()


@app.delete("/api/settings/llm")
async def reset_llm_settings(user: str = Depends(current_user)):
    """Gespeicherte Einstellung verwerfen, wieder die Werte aus der .env verwenden."""
    await llm_settings.reset()
    log.info("KI-Verbindung auf .env-Werte zurückgesetzt von %s", user)
    return await _llm_settings_out()


@app.post("/api/settings/llm/test")
async def test_llm_settings(body: Any = Body(...), _user: str = Depends(current_user)):
    """Formularwerte prüfen, ohne zu speichern: Server erreichbar, Modell vorhanden?"""
    return await llm_settings.check(await llm_settings.from_body(body))


@app.get("/api/status")
async def status(_user: str = Depends(current_user)):
    """Bereitschaft für den Import: Text-Extraktor und Sprachmodell erreichbar?"""
    settings = await llm_settings.current()

    async def extractor() -> bool:
        try:
            async with httpx.AsyncClient(timeout=5) as c:
                return (await c.get(f"{config.EXTRACTOR_URL.rstrip('/')}/health")).status_code < 400
        except httpx.HTTPError:
            return False

    extractor_ok, llm = await asyncio.gather(extractor(), llm_settings.check(settings))
    return {"extractor": extractor_ok, "llm": {**llm, "model": settings.model}, "ok": extractor_ok and llm["ok"]}


if config.STATIC_DIR:
    app.mount("/", StaticFiles(directory=config.STATIC_DIR, html=True), name="frontend")

"""Profil-Service: jede Mitarbeiterin / jeder Mitarbeiter pflegt das eigene Profil
im Europass-Format, getrennt auf Deutsch und Englisch, gespeichert in MongoDB."""

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Any, Coroutine

import httpx
from fastapi import Body, Depends, FastAPI, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pymongo import ReturnDocument
from pymongo.errors import PyMongoError

from . import config, cv_import, hornet, llm_settings, proofread, tracing, translate, versions
from .db import database
from .profiles import LANGUAGES, clean, current_user, now_utc, out

log = logging.getLogger("profile-service")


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

app.include_router(versions.router)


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
    settings = llm_settings.current()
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


# ---------------------------------------------------------------- Korrekturvorschläge und Übersetzung


def _text_and_lang(body: Any, max_chars: int) -> tuple[str, str]:
    text = body.get("text") if isinstance(body, dict) else None
    lang = body.get("lang") if isinstance(body, dict) else None
    if lang not in LANGUAGES:
        raise HTTPException(400, "„lang“ muss de oder en sein")
    if not isinstance(text, str) or not text.strip() or len(text) > max_chars:
        raise HTTPException(400, f"„text“ muss 1 bis {max_chars} Zeichen haben")
    return text, lang


async def _until_disconnect(request: Request, work: Coroutine) -> Any:
    """Bricht der Browser ab, weil weitergetippt wurde, endet auch die Anfrage an das LLM.

    Sonst rechnet ein Modell ohne Grafikkarte an längst überholten Texten weiter.
    """
    task = asyncio.create_task(work)
    try:
        while not (await asyncio.wait({task}, timeout=0.5))[0]:
            if await request.is_disconnected():
                raise HTTPException(499, "Abgebrochen")
        return task.result()
    finally:
        task.cancel()


@app.post("/api/proofread")
async def proofread_text(request: Request, body: Any = Body(...), _user: str = Depends(current_user)):
    """Eine Zeile oder einen Satz prüfen: {text, lang} -> {corrections: [{start, end, original, replacement}]}."""
    text, lang = _text_and_lang(body, proofread.MAX_CHARS)
    return {"corrections": await _until_disconnect(request, proofread.proofread(text, lang, llm_settings.current()))}


@app.post("/api/translate")
async def translate_text(request: Request, body: Any = Body(...), _user: str = Depends(current_user)):
    """Text eines Feldes übersetzen: {text, lang} -> {text}. ``lang`` ist die Zielsprache."""
    text, lang = _text_and_lang(body, translate.MAX_CHARS)
    return {"text": await _until_disconnect(request, translate.translate(text, lang, llm_settings.current()))}


# ---------------------------------------------------------------- Projekte aus hornet


@app.get("/api/hornet/projects")
async def search_hornet_projects(q: str = Query("", max_length=200), _user: str = Depends(current_user)):
    """Projekte in hornet suchen: {projects: [...], total}. Speichert nichts."""
    return await hornet.search(q)


@app.post("/api/hornet/projects/lookup")
async def lookup_hornet_projects(body: Any = Body(...), _user: str = Depends(current_user)):
    """Aktueller Stand verknüpfter Projekte: {ids: [...]} -> {projects: [...], missing: [...]}."""
    return await hornet.lookup(body.get("ids") if isinstance(body, dict) else None)


# ---------------------------------------------------------------- Bereitschaft


@app.get("/api/status")
async def status(_user: str = Depends(current_user)):
    """Bereitschaft für den Import: Text-Extraktor und Sprachmodell erreichbar?"""
    settings = llm_settings.current()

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

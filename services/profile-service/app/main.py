"""Profil-Service: jede Mitarbeiterin / jeder Mitarbeiter pflegt das eigene Profil
im Europass-Format, getrennt auf Deutsch und Englisch. Dazu kommen die gemeinsamen
Projektreferenzen (hornet). Gespeichert wird beides in MongoDB.

Hier steht nur der Aufbau der Anwendung, die Endpunkte liegen in ``routes/``."""

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pymongo.errors import PyMongoError

from . import config, tracing
from .db import database
from .hornet import takeover
from .routes import admin, hornet, profile, references, status, versions, writing

log = logging.getLogger("profile-service")
# uvicorn richtet nur seine eigenen Logger ein, ohne Handler gingen INFO-Meldungen verloren
logging.basicConfig(format="%(levelname)s:     %(message)s")
log.setLevel(logging.INFO)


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
    takeover_task = asyncio.create_task(takeover.run())
    yield
    takeover_task.cancel()
    tracing.shutdown()
    await database.close()


app = FastAPI(title="firefly-ARC", version=config.SERVICE_VERSION, lifespan=lifespan)

if config.CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.CORS_ORIGINS,
        allow_methods=["*"],
        allow_headers=["*"],
    )

for module in (status, profile, versions, admin, writing, hornet, references):
    app.include_router(module.router)

# Zuletzt: fängt alle Pfade ab, die kein Endpunkt sind
if config.STATIC_DIR:
    app.mount("/", StaticFiles(directory=config.STATIC_DIR, html=True), name="frontend")

"""Profil-Service: jede Mitarbeiterin / jeder Mitarbeiter pflegt das eigene Profil
im Europass-Format, getrennt auf Deutsch und Englisch. Dazu kommen die gemeinsamen
Projektreferenzen (hornet). Gespeichert wird beides in MongoDB.

Hier steht nur der Aufbau der Anwendung, die Endpunkte liegen in ``routes/``."""

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pymongo.errors import PyMongoError

from . import config, jobs, tracing
from .db import database
from .hornet import begriffe, takeover, uebersetzung
from .routes import admin, begriffe as begriffe_routes, lebenslauf, linking, profile, references, status, versions, writing

log = logging.getLogger("profile-service")
# uvicorn richtet nur seine eigenen Logger ein, ohne Handler gingen INFO-Meldungen verloren
logging.basicConfig(format="%(levelname)s:     %(message)s")
log.setLevel(logging.INFO)


CONNECT_ATTEMPTS = 10
CONNECT_PAUSE = 3   # Sekunden


async def _connect_database() -> None:
    """Beim Start per docker compose kann MongoDB noch hochfahren: mehrfach versuchen."""
    for attempt in range(1, CONNECT_ATTEMPTS + 1):
        try:
            return await database.connect(config.MONGODB_URI, config.MONGODB_DB)
        except PyMongoError as exc:
            await database.close()
            if attempt == CONNECT_ATTEMPTS:
                raise
            log.warning("MongoDB noch nicht erreichbar (Versuch %s/%s): %s", attempt, CONNECT_ATTEMPTS, exc)
            await asyncio.sleep(CONNECT_PAUSE)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await _connect_database()
    await begriffe.abgleichen()
    tracing.init()
    takeover_task = asyncio.create_task(takeover.run())
    uebersetzung.start()
    yield
    uebersetzung.arbeiter.stop()
    takeover_task.cancel()
    jobs.stop()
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

for module in (status, profile, versions, lebenslauf, admin, writing, linking, references, begriffe_routes):
    app.include_router(module.router)


@app.exception_handler(begriffe.UngueltigerWert)
async def invalid_value(_request: Request, exc: begriffe.UngueltigerWert) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, 422)


# Zuletzt: fängt alle Pfade ab, die kein Endpunkt sind
if config.STATIC_DIR:
    app.mount("/", StaticFiles(directory=config.STATIC_DIR, html=True), name="frontend")

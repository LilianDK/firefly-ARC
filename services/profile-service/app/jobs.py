"""Lange Aufträge an das Sprachmodell, unabhängig von der Dauer einer einzelnen Anfrage.

Die Route vor firefly bricht Anfragen nach ihrer eigenen Frist ab (Fehler 504), das Sprachmodell braucht aber oft länger.
Deshalb läuft die Arbeit als Auftrag weiter: Ist sie nach ``WAIT_SECONDS`` nicht fertig, kommt 202 mit ``{"auftrag": id}``, und
die Oberfläche fragt mit ``GET /api/auftraege/{id}`` nach, bis das Ergebnis oder der Fehler da ist.

Die Aufträge liegen nur im Arbeitsspeicher, weil Lebenslaufdaten vor dem Speichern nicht in die Datenbank sollen.
Nach einem Neustart sind sie weg, und der Dienst darf nur mit einer Replik laufen.
"""

import asyncio
from collections.abc import Coroutine
from typing import Any, NamedTuple
from uuid import uuid4

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

WAIT_SECONDS = 5     # muss unter der Frist der Route liegen
KEEP_SECONDS = 600   # so lange lässt sich ein fertiges Ergebnis abholen
CHECK_SECONDS = 0.5  # so oft wird geprüft, ob der Browser noch wartet


class Job(NamedTuple):
    user: str
    task: asyncio.Task
    live: bool  # endet, sobald der Browser nicht mehr wartet


_jobs: dict[str, Job] = {}


async def start(user: str, work: Coroutine, live: Request | None = None) -> Any:
    """Auftrag starten. Liefert das Ergebnis, wenn es schnell geht, sonst 202 mit der Kennung.

    ``live``: die Anfrage, wenn der Auftrag enden soll, sobald der Browser abbricht, weil weitergetippt oder abgebrochen
    wurde. Sonst rechnet ein Modell ohne Grafikkarte an längst überholten Texten weiter."""
    job_id = uuid4().hex
    task = asyncio.create_task(work)
    _jobs[job_id] = Job(user, task, live is not None)
    task.add_done_callback(lambda _: asyncio.get_running_loop().call_later(KEEP_SECONDS, _jobs.pop, job_id, None))
    return await result(user, job_id, live)


async def result(user: str, job_id: str, request: Request | None = None) -> Any:
    """Kurz auf den Auftrag warten: Ergebnis, Fehler des Auftrags oder 202, wenn er noch läuft."""
    job = _jobs.get(job_id)
    if job is None or job.user != user:
        raise HTTPException(404, "Der Vorgang wurde unterbrochen. Bitte erneut versuchen.")
    remaining = WAIT_SECONDS
    while remaining > 0:
        step = min(CHECK_SECONDS, remaining)
        if (await asyncio.wait({job.task}, timeout=step))[0]:
            return job.task.result()
        remaining -= step
        if job.live and request is not None and await request.is_disconnected():
            job.task.cancel()
            _jobs.pop(job_id, None)
            raise HTTPException(499, "Abgebrochen")
    return JSONResponse({"auftrag": job_id}, status_code=202)


def stop() -> None:
    for job in _jobs.values():
        job.task.cancel()
    _jobs.clear()

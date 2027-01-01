"""Lange Aufträge an das Sprachmodell, unabhängig von der Dauer einer einzelnen Anfrage.

Die Route vor firefly bricht Anfragen nach ihrer eigenen Frist ab (Fehler 504), ein Import dauert aber oft länger.
Deshalb läuft er als Auftrag weiter: Ist er nach ``WAIT_SECONDS`` nicht fertig, kommt 202 mit ``{"auftrag": id}``, und
die Oberfläche fragt mit ``GET /api/auftraege/{id}`` nach, bis das Ergebnis oder der Fehler da ist.

Die Aufträge liegen nur im Arbeitsspeicher, weil Lebenslaufdaten vor dem Speichern nicht in die Datenbank sollen.
Nach einem Neustart sind sie weg, und der Dienst darf nur mit einer Replik laufen.
"""

import asyncio
from collections.abc import Coroutine
from typing import Any, NamedTuple
from uuid import uuid4

from fastapi import HTTPException
from fastapi.responses import JSONResponse

WAIT_SECONDS = 5     # muss unter der Frist der Route liegen
KEEP_SECONDS = 600   # so lange lässt sich ein fertiges Ergebnis abholen


class Job(NamedTuple):
    user: str
    task: asyncio.Task


_jobs: dict[str, Job] = {}


async def start(user: str, work: Coroutine) -> Any:
    """Auftrag starten. Liefert das Ergebnis, wenn es schnell geht, sonst 202 mit der Kennung."""
    job_id = uuid4().hex
    task = asyncio.create_task(work)
    _jobs[job_id] = Job(user, task)
    task.add_done_callback(lambda _: asyncio.get_running_loop().call_later(KEEP_SECONDS, _jobs.pop, job_id, None))
    return await result(user, job_id)


async def result(user: str, job_id: str) -> Any:
    """Kurz auf den Auftrag warten: Ergebnis, Fehler des Auftrags oder 202, wenn er noch läuft."""
    job = _jobs.get(job_id)
    if job is None or job.user != user:
        raise HTTPException(404, "Der Vorgang wurde unterbrochen. Bitte die Datei erneut hochladen.")
    done, _ = await asyncio.wait({job.task}, timeout=WAIT_SECONDS)
    if not done:
        return JSONResponse({"auftrag": job_id}, status_code=202)
    return job.task.result()


def stop() -> None:
    for job in _jobs.values():
        job.task.cancel()
    _jobs.clear()

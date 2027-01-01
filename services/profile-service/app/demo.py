"""Dummy-Daten zum Ausprobieren: 15 erfundene Profile und 20 erfundene Projektreferenzen (demo_data.json).

    python -m app.demo laden        anlegen oder auf den Ausgangsstand zurücksetzen
    python -m app.demo entfernen    alle Dummy-Daten löschen

Kennungen beginnen mit ``demo-``, Referenznummern mit ``hornet-arc-demo-``. Andere Daten bleiben
unberührt, und die fortlaufenden Referenznummern werden nicht verbraucht.
"""

import asyncio
import json
import sys
from pathlib import Path

from . import config
from .db import database
from .hornet import begriffe
from .hornet.models import ReferenzIn
from .profiles import clean, now_utc

DATA = Path(__file__).with_name("demo_data.json")


def read() -> tuple[list[dict], list[dict]]:
    """Profile und Referenzen, geprüft wie Eingaben über die API."""
    data = json.loads(DATA.read_text(encoding="utf-8"))
    profiles = [{"ownerId": p["ownerId"], **clean(p)} for p in data["profiles"]]
    references = [
        {"_id": r["_id"], "refnr": r["refnr"], **ReferenzIn.model_validate(r).model_dump()} for r in data["references"]
    ]
    return profiles, references


async def load() -> str:
    profiles, references = read()
    listen = await begriffe.laden()
    references = [listen.einsetzen(ref) for ref in references]
    now = now_utc()
    for collection, key, docs in ((database.references, "_id", references), (database.profiles, "ownerId", profiles)):
        for doc in docs:
            await collection.update_one(
                {key: doc[key]}, {"$set": {**doc, "updatedAt": now}, "$setOnInsert": {"createdAt": now}, "$unset": {"translations": ""}},
                upsert=True,
            )
    return f"{len(profiles)} Dummy-Profile und {len(references)} Dummy-Referenzen geladen"


async def remove() -> str:
    """Löscht nur die Kennungen aus demo_data.json, bei den Profilen samt weiterer Versionen."""
    profiles, references = read()
    owners = {"ownerId": {"$in": [p["ownerId"] for p in profiles]}}
    await database.versions.delete_many(owners)
    await database.profile_translations.delete_many(owners)
    removed = (await database.profiles.delete_many(owners)).deleted_count
    refs = (await database.references.delete_many({"_id": {"$in": [r["_id"] for r in references]}})).deleted_count
    return f"{removed} Dummy-Profile und {refs} Dummy-Referenzen entfernt"


COMMANDS = {"laden": load, "entfernen": remove}


async def main(command: str) -> None:
    await database.connect(config.MONGODB_URI, config.MONGODB_DB)
    try:
        print(await COMMANDS[command]())
    finally:
        await database.close()


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in COMMANDS:
        sys.exit("Aufruf: python -m app.demo laden | entfernen")
    asyncio.run(main(sys.argv[1]))

"""Bezeichnungen und Auswahllisten der Projektreferenzen, die Admins in der Oberfläche pflegen.

In der Sammlung ``reference_settings`` steht nur, was vom Ausgelieferten (labels.py) abweicht: ein Dokument
``bezeichnungen`` und je Auswahlliste eines. Ohne Dokument gilt labels.py.

Die Referenzen speichern den deutschen Namen eines Listeneintrags. Beim Umbenennen merkt sich der Eintrag den früheren
Namen (``frueher``), danach werden die Referenzen umgestellt. Bricht das ab, holt ``abgleichen()`` es nach, beim Start und
vor der nächsten Änderung. Auch Importe und offene Formulare mit dem früheren Namen landen so beim richtigen Eintrag.
"""

import re
import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator
from pymongo.errors import DuplicateKeyError

from ..db import database
from ..profiles import now_utc
from .labels import BEZEICHNUNGEN, LISTEN, MAX_EINTRAEGE, MAX_NAME, OFFEN_IM_LEBENSLAUF, STANDARD

Liste = Literal["klassifizierung", "themen", "kritis"]
NAMEN = "bezeichnungen"
WAS = {"klassifizierung": "Klassifizierung", "themen": "Thema", "kritis": "KRITIS-Sektor"}
# Semikolon trennt die Themen im CSV-Export, geschweifte Klammern sind in den Übersetzungen Platzhalter
_VERBOTEN = re.compile(r"[;{}\x00-\x1f\x7f]")


class UngueltigerWert(ValueError):
    """Eingabe passt nicht zu den gepflegten Listen: 422."""


class VeralteterStand(Exception):
    """Ein anderer Admin hat inzwischen gespeichert: 409."""


# ---------------------------------------------------------------- Eingaben


def _sauber(value: str) -> str:
    value = re.sub(r" +", " ", value.strip())
    if _VERBOTEN.search(value):
        raise ValueError("Semikolon, geschweifte Klammern und Zeilenumbrüche sind nicht erlaubt")
    return value


Name = Annotated[str, Field(max_length=MAX_NAME)]


class NameIn(BaseModel):
    de: Name = ""  # deutscher Name
    en: Name = ""  # englischer Name, leer: wie Deutsch

    _pruefen = field_validator("de", "en")(_sauber)


class EintragIn(NameIn):
    id: str | None = Field(default=None, max_length=40)  # leer bei einem neuen Eintrag
    aktiv: bool = True  # False: für neue Referenzen ausgeblendet


class BezeichnungenIn(BaseModel):
    revision: int = Field(ge=0)  # Stand, auf dem die Änderung beruht
    eintraege: dict[str, NameIn]  # Schlüssel aus labels.py; leer = ausgelieferte Bezeichnung


class ListeIn(BaseModel):
    revision: int = Field(ge=0)  # Stand, auf dem die Änderung beruht
    eintraege: list[EintragIn] = Field(min_length=1, max_length=MAX_EINTRAEGE)  # in der gewünschten Reihenfolge


# ---------------------------------------------------------------- Lesen


def _eintraege(liste: str, doc: dict) -> list[dict]:
    """Einträge einer Liste. Was seit der letzten Änderung neu ausgeliefert wurde, steht am Ende."""
    eintraege = [dict(e) for e in doc.get("eintraege") or []]
    bekannt = {e["id"] for e in eintraege}
    neu = [{"id": key, "de": de, "en": en, "aktiv": True, "frueher": []}
           for key, (de, en) in LISTEN[liste].items() if key not in bekannt]
    return eintraege + neu


class Begriffe:
    """Stand aller Bezeichnungen und Listen zu einem Zeitpunkt."""

    def __init__(self, docs: dict[str, dict]):
        self.docs = docs
        self.listen = {liste: _eintraege(liste, docs.get(liste, {})) for liste in LISTEN}
        eigene = docs.get(NAMEN, {}).get("eintraege") or {}
        self.namen = {key: {"de": de, "en": en, **eigene.get(key, {})} for key, (de, en) in BEZEICHNUNGEN.items()}

    def name(self, key: str) -> str:
        """Deutsche Bezeichnung eines Feldes."""
        return self.namen[key]["de"]

    def auswahl(self, liste: str) -> list[str]:
        """Namen, die für neue Referenzen zur Wahl stehen."""
        return [e["de"] for e in self.listen[liste] if e["aktiv"]]

    def finden(self, liste: str, name: str) -> dict | None:
        """Eintrag mit diesem Namen, sonst der, der früher so hieß."""
        eintraege = self.listen[liste]
        return next((e for e in eintraege if e["de"] == name), None) or next((e for e in eintraege if name in e["frueher"]), None)

    def vertraulich(self, klassifizierung: str) -> bool:
        """Müssen Auftraggeber und Beschreibung aus dem Lebenslauf bleiben? Im Zweifel ja."""
        eintrag = self.finden("klassifizierung", klassifizierung)
        return eintrag is None or eintrag["id"] not in OFFEN_IM_LEBENSLAUF

    def _wert(self, liste: str, wert: str | None, bisher: list[str]) -> str:
        if wert is None:
            return next(e["de"] for e in self.listen[liste] if e["id"] == STANDARD[liste])
        if eintrag := self.finden(liste, wert):
            return eintrag["de"]
        if wert in bisher:   # steht schon so in der Referenz
            return wert
        raise UngueltigerWert(f"{WAS[liste]} „{wert}“ steht nicht in der Auswahlliste.")

    def einsetzen(self, werte: dict, alt: dict | None = None) -> dict:
        """Werte einer Referenz mit den heutigen Namen der Listeneinträge. ``alt``: bisherige Fassung der Referenz."""
        alt = alt or {}
        einzeln = {liste: self._wert(liste, werte[liste], [alt.get(liste)]) for liste in STANDARD}
        themen = [self._wert("themen", thema, alt.get("themen") or []) for thema in werte["themen"]]
        return {**werte, **einzeln, "themen": list(dict.fromkeys(themen))}

    def out(self) -> dict:
        """Für die Oberfläche: alle Bezeichnungen und Listen, die ausgeblendeten Einträge sind dabei."""
        listen = {liste: [{key: e[key] for key in ("id", "de", "en", "aktiv", "frueher")} for e in eintraege]
                  for liste, eintraege in self.listen.items()}
        return {"bezeichnungen": self.namen, "listen": listen, "standard": STANDARD}


async def laden() -> Begriffe:
    return Begriffe({doc["_id"]: doc async for doc in database.reference_settings.find({})})


async def _anzahl(liste: str) -> dict[str, int]:
    """Wie viele Referenzen nutzen welchen Namen?"""
    stufen = [{"$unwind": "$themen"}] if liste == "themen" else []
    rows = await database.references.aggregate([*stufen, {"$group": {"_id": f"${liste}", "anzahl": {"$sum": 1}}}])
    return {row["_id"]: row["anzahl"] async for row in rows}


async def fuer_admins() -> dict:
    """Wie ``Begriffe.out()``, dazu Stand, Ausgeliefertes und Verwendung."""
    begriffe = await laden()

    def stand(name: str) -> dict:
        doc = begriffe.docs.get(name, {})
        at = doc.get("updatedAt")
        return {"revision": doc.get("revision", 0), "updatedAt": at.isoformat() if at else None, "updatedBy": doc.get("updatedBy")}

    listen = {}
    for liste, eintraege in begriffe.listen.items():
        anzahl = await _anzahl(liste)
        listen[liste] = {**stand(liste), "eintraege": [{
            **{key: e[key] for key in ("id", "de", "en", "aktiv")},
            "anzahl": anzahl.get(e["de"], 0),
            "ausgeliefert": e["id"] in LISTEN[liste],
            "standard": STANDARD.get(liste) == e["id"],
            **({"imLebenslauf": e["id"] in OFFEN_IM_LEBENSLAUF} if liste == "klassifizierung" else {}),
        } for e in eintraege]}
    namen = {key: {**begriffe.namen[key], "standard": {"de": de, "en": en}} for key, (de, en) in BEZEICHNUNGEN.items()}
    return {"bezeichnungen": {**stand(NAMEN), "eintraege": namen}, "listen": listen}


# ---------------------------------------------------------------- Schreiben


async def _speichern(name: str, revision: int, eintraege: dict | list, user: str) -> None:
    werte = {"eintraege": eintraege, "revision": revision + 1, "updatedAt": now_utc(), "updatedBy": user}
    if revision == 0:
        try:
            await database.reference_settings.insert_one({"_id": name, **werte})
        except DuplicateKeyError as exc:
            raise VeralteterStand from exc
    elif not (await database.reference_settings.update_one({"_id": name, "revision": revision}, {"$set": werte})).matched_count:
        raise VeralteterStand


async def bezeichnungen_speichern(data: BezeichnungenIn, user: str) -> None:
    eigene = {}
    for key, neu in data.eintraege.items():
        if key not in BEZEICHNUNGEN:
            raise UngueltigerWert(f"Die Bezeichnung „{key}“ gibt es nicht.")
        de, en = BEZEICHNUNGEN[key]
        geaendert = {"de": neu.de or de, "en": neu.en or (en if neu.de in ("", de) else neu.de)}
        if geaendert != {"de": de, "en": en}:
            eigene[key] = geaendert
    await _speichern(NAMEN, data.revision, eigene, user)


def _doppelte_pruefen(eintraege: list[EintragIn]) -> None:
    for sprache in ("de", "en"):
        gesehen = set()
        for e in eintraege:
            name = getattr(e, sprache) or e.de
            if name.casefold() in gesehen:
                raise UngueltigerWert(f"„{name}“ steht doppelt in der Liste.")
            gesehen.add(name.casefold())


def _vergebene_pruefen(liste: str, name: str, andere: list[dict]) -> None:
    """Ein Name, den bis eben ein anderer Eintrag trug, steht noch in Referenzen: Beides in einem Schritt würde sie vermischen.

    Bei der Klassifizierung gilt das auch für frühere Namen. Sonst bekäme ein älterer Export eine andere Einstufung."""
    key = name.casefold()
    for e in andere:
        if e["de"].casefold() == key:
            raise UngueltigerWert(f"„{name}“ hieß bis eben ein anderer Eintrag. Bitte zuerst dessen neuen Namen speichern.")
        if liste == "klassifizierung" and key in (f.casefold() for f in e["frueher"]):
            raise UngueltigerWert(f"„{name}“ war früher der Name einer anderen Klassifizierung und lässt sich nicht neu vergeben.")


async def liste_speichern(liste: Liste, data: ListeIn, user: str) -> None:
    await abgleichen()
    begriffe = await laden()
    if begriffe.docs.get(liste, {}).get("revision", 0) != data.revision:
        raise VeralteterStand
    bisher = {e["id"]: e for e in begriffe.listen[liste]}
    ids = [e.id for e in data.eintraege if e.id]
    if len(set(ids)) != len(ids) or not set(ids) <= set(bisher):
        raise UngueltigerWert("Die Liste passt nicht zum gespeicherten Stand. Bitte neu laden.")
    if not all(e.de for e in data.eintraege):
        raise UngueltigerWert("Jeder Eintrag braucht einen deutschen Namen.")
    _doppelte_pruefen(data.eintraege)
    await _entfernte_pruefen(liste, [e for key, e in bisher.items() if key not in ids])

    neu = []
    for e in data.eintraege:
        alt = bisher.get(e.id or "")
        _vergebene_pruefen(liste, e.de, [b for b in bisher.values() if b is not alt])
        if alt and alt["id"] == STANDARD.get(liste) and not e.aktiv:
            raise UngueltigerWert(f"„{e.de}“ gilt, wenn nichts angegeben ist, und lässt sich nicht ausblenden.")
        frueher = [f for f in (*alt["frueher"], alt["de"]) if f != e.de] if alt else []
        neu.append({"id": alt["id"] if alt else uuid.uuid4().hex[:12], "de": e.de, "en": e.en or e.de, "aktiv": e.aktiv,
                    "frueher": list(dict.fromkeys(frueher))})
    heute = {e["de"] for e in neu}
    for e in neu:
        e["frueher"] = [f for f in e["frueher"] if f not in heute]
    await _speichern(liste, data.revision, neu, user)
    await abgleichen()


async def _entfernte_pruefen(liste: str, entfernte: list[dict]) -> None:
    if not entfernte:
        return
    anzahl = await _anzahl(liste)
    for e in entfernte:
        if e["id"] in LISTEN[liste]:
            raise UngueltigerWert(f"„{e['de']}“ gehört zur Anwendung und lässt sich nur ausblenden.")
        if anzahl.get(e["de"]):
            raise UngueltigerWert(f"„{e['de']}“ steht noch in Referenzen und lässt sich nur ausblenden.")


async def abgleichen() -> None:
    """Stellt Referenzen, in denen noch ein früherer Name steht, auf den heutigen um."""
    for liste, eintraege in (await laden()).listen.items():
        for e in eintraege:
            if not e["frueher"]:
                continue
            feld = "themen.$[alt]" if liste == "themen" else liste
            filter_ = {"array_filters": [{"alt": {"$in": e["frueher"]}}]} if liste == "themen" else {}
            await database.references.update_many({liste: {"$in": e["frueher"]}}, {"$set": {feld: e["de"]}}, **filter_)

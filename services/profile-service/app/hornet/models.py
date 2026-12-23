"""Eingabe- und Ausgabemodelle der REST-API (Prüfung der Formularwerte)."""
from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from .labels import KEIN_KRITIS, KLASSIFIZIERUNGEN, KRITIS, MAX_LAENGE, MONTH, STANDARD_KLASSIFIZIERUNG, THEMEN

KritisT = Literal[KRITIS]
ThemaT = Literal[THEMEN]
KlassifizierungT = Literal[KLASSIFIZIERUNGEN]

_STRIPPED = ("name", "kunde", "beschreibung", "situation", "herausforderungen", "loesung", "sonstiges",
             "abteilung", "sharepoint", "von", "bis")


def _start(m: str) -> str:
    """Ein Jahr allein meint beim Start den Januar ..."""
    return m if len(m) == 7 else m + "-01"


def _end(m: str) -> str:
    """... und beim Ende den Dezember."""
    return m if len(m) == 7 else m + "-12"


class ReferenzIn(BaseModel):
    name: str = Field(min_length=1, max_length=MAX_LAENGE["name"])
    kunde: str = Field(min_length=1, max_length=MAX_LAENGE["kunde"])
    von: str
    bis: str = ""
    laufend: bool = False
    volumenPT: Optional[float] = Field(default=None, ge=0)   # Personentage
    volumenEUR: Optional[float] = Field(default=None, ge=0)  # Auftragswert in Euro
    # älteres Format (ein Wert plus Einheit), bei der Eingabe weiter erlaubt, z. B. aus einem alten JSON-Export
    volumenWert: Optional[float] = Field(default=None, ge=0, exclude=True)
    volumenEinheit: Optional[Literal["PT", "EUR"]] = Field(default=None, exclude=True)
    klassifizierung: KlassifizierungT = STANDARD_KLASSIFIZIERUNG
    beschreibung: str = Field(min_length=1, max_length=MAX_LAENGE["beschreibung"])
    situation: str = Field(default="", max_length=MAX_LAENGE["situation"])
    herausforderungen: str = Field(default="", max_length=MAX_LAENGE["herausforderungen"])
    loesung: str = Field(default="", max_length=MAX_LAENGE["loesung"])
    sonstiges: str = Field(default="", max_length=MAX_LAENGE["sonstiges"])
    abteilung: str = Field(default="", max_length=MAX_LAENGE["abteilung"])     # Abteilungskürzel, im Formular Pflicht
    sharepoint: str = Field(default="", max_length=MAX_LAENGE["sharepoint"])  # Link zum SharePoint
    kritis: KritisT = KEIN_KRITIS
    themen: list[ThemaT] = Field(default_factory=list)

    @field_validator(*_STRIPPED, mode="before")
    @classmethod
    def strip(cls, v):
        return (v or "").strip() if isinstance(v, str) or v is None else v

    @model_validator(mode="after")
    def check(self):
        if self.volumenPT is None and self.volumenEUR is None and self.volumenWert is not None:
            if self.volumenEinheit == "EUR":
                self.volumenEUR = self.volumenWert
            else:
                self.volumenPT = self.volumenWert
        if self.volumenPT is None and self.volumenEUR is None:
            raise ValueError("Bitte ein Volumen in PT oder EUR angeben (oder beides)")
        self.themen = list(dict.fromkeys(self.themen))
        if self.sharepoint and not re.match(r"^https?://\S+$", self.sharepoint):
            raise ValueError("'sharepoint' muss ein Link sein, der mit http:// oder https:// beginnt")
        if not MONTH.match(self.von):
            raise ValueError("'von' muss im Format JJJJ-MM oder JJJJ sein")
        if self.laufend:
            self.bis = ""
        else:
            if not MONTH.match(self.bis):
                raise ValueError("'bis' muss im Format JJJJ-MM oder JJJJ sein oder 'laufend' gesetzt werden")
            if _end(self.bis) < _start(self.von):
                raise ValueError("'bis' liegt vor 'von'")
        return self


class Referenz(ReferenzIn):
    id: str
    refnr: str = ""
    createdAt: str
    updatedAt: str


class UmbenennenIn(BaseModel):
    alt: str = Field(max_length=MAX_LAENGE["abteilung"])
    neu: str = Field(min_length=1, max_length=MAX_LAENGE["abteilung"])


class AuswahlIn(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=500)

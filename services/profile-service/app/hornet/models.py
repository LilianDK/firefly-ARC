"""Eingabe- und Ausgabemodelle der REST-API (Prüfung der Formularwerte)."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .labels import MAX_EINTRAEGE, MAX_LAENGE, MAX_NAME, MONTH
from .uebersetzung import FELDER

# Name aus einer Auswahlliste. Welche es gibt, legen Admins fest, das prüft begriffe.py beim Speichern
Eintrag = Annotated[str, Field(max_length=MAX_NAME)]


def _start(m: str) -> str:
    """Ein Jahr allein meint beim Start den Januar ..."""
    return m if len(m) == 7 else m + "-01"


def _end(m: str) -> str:
    """... und beim Ende den Dezember."""
    return m if len(m) == 7 else m + "-12"


class ReferenzIn(BaseModel):
    name: str = Field(min_length=1, max_length=MAX_LAENGE["name"])  # Projektname
    kunde: str = Field(min_length=1, max_length=MAX_LAENGE["kunde"])  # Auftraggeber
    von: str  # Beginn des Projekts als JJJJ-MM oder JJJJ
    bis: str = ""  # Ende des Projekts als JJJJ-MM oder JJJJ, leer bei laufenden Projekten
    laufend: bool = False  # Projekt läuft noch
    volumenPT: float | None = Field(default=None, ge=0)   # Personentage
    volumenEUR: float | None = Field(default=None, ge=0)  # Auftragswert in Euro
    # älteres Format (ein Wert plus Einheit), bei der Eingabe weiter erlaubt, z. B. aus einem alten JSON-Export
    volumenWert: float | None = Field(default=None, ge=0, exclude=True)  # Volumen im älteren Format, die Einheit steht in volumenEinheit
    volumenEinheit: Literal["PT", "EUR"] | None = Field(default=None, exclude=True)  # Einheit zu volumenWert: Personentage oder Euro
    klassifizierung: Eintrag | None = None  # Informationsklassifizierung nach Schutzbedarf, ohne Angabe „Intern“
    beschreibung: str = Field(min_length=1, max_length=MAX_LAENGE["beschreibung"])  # kurze Projektbeschreibung
    situation: str = Field(default="", max_length=MAX_LAENGE["situation"])  # Ausgangssituation des Kunden
    herausforderungen: str = Field(default="", max_length=MAX_LAENGE["herausforderungen"])  # Herausforderungen im Projekt
    loesung: str = Field(default="", max_length=MAX_LAENGE["loesung"])  # Lösung, die im Projekt umgesetzt wurde
    sonstiges: str = Field(default="", max_length=MAX_LAENGE["sonstiges"])  # weitere Angaben
    abteilung: str = Field(default="", max_length=MAX_LAENGE["abteilung"])     # Abteilungskürzel, im Formular Pflicht
    kritis: Eintrag | None = None  # KRITIS-Sektor, genau einer je Referenz, ohne Angabe „Kein KRITIS“
    themen: list[Eintrag] = Field(default_factory=list, max_length=MAX_EINTRAEGE)  # Themen des Projekts, mehrere möglich

    geaendert: list[str] | None = Field(default=None, exclude=True)  # Textfelder, die im Formular geändert wurden, für die Übersetzung

    @model_validator(mode="before")
    @classmethod
    def unveraendertes_kuerzen(cls, data):
        """Eine Übersetzung kann länger sein als die Eingabe erlaubt. Unveränderte Texte ersetzt der Server ohnehin durch den gespeicherten."""
        if not isinstance(data, dict) or not isinstance(data.get("geaendert"), list):
            return data
        return {k: v[:MAX_LAENGE[k]] if k in FELDER and k not in data["geaendert"] and isinstance(v, str) else v for k, v in data.items()}

    @field_validator(*MAX_LAENGE, "von", "bis", mode="before")
    @classmethod
    def strip(cls, v):
        return (v or "").strip() if isinstance(v, str) or v is None else v

    @model_validator(mode="after")
    def check(self):
        self._check_volumen()
        self._check_zeitraum()
        return self

    def _check_volumen(self) -> None:
        if self.volumenPT is None and self.volumenEUR is None:
            if self.volumenWert is None:
                raise ValueError("Bitte ein Volumen in PT oder EUR angeben (oder beides)")
            if self.volumenEinheit == "EUR":
                self.volumenEUR = self.volumenWert
            else:
                self.volumenPT = self.volumenWert

    def _check_zeitraum(self) -> None:
        if not MONTH.match(self.von):
            raise ValueError("'von' muss im Format JJJJ-MM oder JJJJ sein")
        if self.laufend:
            self.bis = ""
            return
        if not MONTH.match(self.bis):
            raise ValueError("'bis' muss im Format JJJJ-MM oder JJJJ sein oder 'laufend' gesetzt werden")
        if _end(self.bis) < _start(self.von):
            raise ValueError("'bis' liegt vor 'von'")


class Referenz(ReferenzIn):
    id: str  # zufällige interne Kennung
    refnr: str = ""  # lesbare Nummer, z. B. hornet-arc-0001, wird nie wiederverwendet
    createdAt: str  # Zeitpunkt, zu dem die Referenz angelegt wurde
    updatedAt: str  # Zeitpunkt der letzten Änderung
    uebersetzung: dict[str, dict[str, str]] = {}  # je Textfeld: source (Sprache der Quelle) und state (pending, translated, same)


class AbteilungIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    kuerzel: str = Field(min_length=1, max_length=MAX_LAENGE["abteilung"])  # neues Abteilungskürzel


class UmbenennenIn(BaseModel):
    alt: str = Field(max_length=MAX_LAENGE["abteilung"])  # bisheriges Abteilungskürzel
    neu: str = Field(min_length=1, max_length=MAX_LAENGE["abteilung"])  # neues Abteilungskürzel


class AuswahlIn(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=500)  # Kennungen der ausgewählten Referenzen

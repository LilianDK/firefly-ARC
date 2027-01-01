"""Inhalt des Lebenslaufs, wie ihn die Vorschau zeigt: Kopf, Abschnitte, Absätze."""

import re
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field, JsonValue

# In XML und damit in ODT verboten, gelangt aber per Kopieren und Einfügen in Formulare
_CONTROL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")
_LINK = re.compile(r"(https?|mailto|tel):", re.I)

Text = Annotated[str, Field(max_length=20_000), AfterValidator(lambda value: _CONTROL.sub("", value))]
Href = Annotated[Text, AfterValidator(lambda value: value if _LINK.match(value) else "")]


class Run(BaseModel):
    """Textstück mit einheitlicher Auszeichnung."""

    text: Text
    bold: bool = False
    italic: bool = False
    muted: bool = False
    href: Href = ""


Runs = Annotated[list[Run], Field(max_length=100)]


class Paragraph(BaseModel):
    kind: Literal["paragraph"]
    runs: Runs
    small: bool = False


class Bullets(BaseModel):
    kind: Literal["list"]
    items: list[Runs] = Field(max_length=500)


Content = Annotated[Paragraph | Bullets, Field(discriminator="kind")]


class Row(BaseModel):
    label: Text
    content: list[Content] = Field(max_length=20)


class Labeled(BaseModel):
    """Beschriftete Zeilen, z. B. die Eigenleistung nach STAR."""

    kind: Literal["labeled"]
    rows: list[Row] = Field(max_length=20)


class Entry(BaseModel):
    """Eintrag mit Zeitraum links und Inhalt rechts."""

    kind: Literal["entry"]
    when: Text = ""
    title: Runs = []
    sub: Runs = []
    meta: Runs = []
    body: list[Annotated[Paragraph | Bullets | Labeled, Field(discriminator="kind")]] = Field([], max_length=50)


class Cell(BaseModel):
    text: Text = ""
    head: bool = False
    note: bool = False
    colspan: int = Field(1, ge=1, le=12)
    rowspan: int = Field(1, ge=1, le=12)


class Table(BaseModel):
    """Tabelle. Die ersten ``head`` Zeilen sind der Tabellenkopf."""

    kind: Literal["table"]
    head: int = Field(0, ge=0, le=5)
    rows: list[Annotated[list[Cell], Field(max_length=12)]] = Field(min_length=1, max_length=200)

    def grid(self) -> list[list[Cell | None]]:
        """Rechteckiges Raster; None steht für Felder, die eine verbundene Zelle überdeckt."""
        covered: set[tuple[int, int]] = set()
        grid = []
        for y, row in enumerate(self.rows):
            line: list[Cell | None] = []
            for cell in row:
                while (y, len(line)) in covered:
                    line.append(None)
                x = len(line)
                covered |= {(y + dy, x + dx) for dy in range(cell.rowspan) for dx in range(cell.colspan)}
                line += [cell] + [None] * (cell.colspan - 1)
            while (y, len(line)) in covered:
                line.append(None)
            grid.append(line)
        width = max(map(len, grid))
        return [line + [Cell()] * (width - len(line)) for line in grid]


Block = Annotated[Entry | Paragraph | Bullets | Labeled | Table, Field(discriminator="kind")]


class Section(BaseModel):
    title: Text
    blocks: list[Block] = Field(max_length=500)


class _Datei(BaseModel):
    title: Text   # „Lebenslauf“ oder „Curriculum vitae“, für Dateiname und Eigenschaften
    name: Text = ""

    def filename(self, extension: str) -> str:
        """„Lebenslauf-Erika-Mustermann.pdf“."""
        stem = re.sub(r"[^\w]+", "-", f"{self.title} {self.name}").strip("-_")[:100]
        return f"{stem or 'Lebenslauf'}.{extension}"


class Daten(_Datei):
    """Für YAML: die Angaben selbst statt ihrer Darstellung. Den Aufbau bestimmt ``cv-data.js``."""

    lebenslauf: dict[str, JsonValue]


class Document(_Datei):
    lang: Literal["de", "en"] = "de"
    job: Text = ""
    facts: list[Runs] = Field([], max_length=20)
    photo: Annotated[str, Field(max_length=14_000_000)] = ""   # data:image/…;base64,…
    sections: list[Section] = Field([], max_length=30)

#!/usr/bin/env python3
"""Zeichnet frontend/public/datenmodell.yaml als ER-Diagramm mit Krähenfuß-Notation, auf Deutsch und Englisch.

Nach jeder Änderung am Datenmodell ausführen (braucht nur PyYAML):

    pip install pyyaml
    python docs/er-diagramm.py

Schreibt frontend/public/img/datenmodell-de.svg und -en.svg, zu sehen unter „Datenmodell“ in der
Kopfzeile. Felder und Typen kommen aus der YAML-Datei. Ein neuer Abschnitt des Lebenslaufs braucht
zusätzlich einen Platz in LEFT oder RIGHT.
"""
from html import escape
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFS = yaml.safe_load((ROOT / "frontend" / "public" / "datenmodell.yaml").read_text(encoding="utf-8"))["$defs"]
OUTPUT = ROOT / "frontend" / "public" / "img"

# Abschnitte des Lebenslaufs links und rechts davon, jeweils von oben nach unten
LEFT = ["personal", "work", "education", "digitalSkills", "misc"]
RIGHT = ["languages", "projects", "certificates", "publications", "conferences", "memberships"]

EN = {
    "Datenmodell firefly-ARC": "firefly-ARC data model",
    "ER-Diagramm in Krähenfuß-Notation": "ER diagram in crow's foot notation",
    "Profil (Standardversion)": "Profile (default version)", "Weitere Profilversion": "Further profile version",
    "Sammlung": "Collection", "Lebenslauf": "CV", "Sprachfassung de oder en": "Language version de or en",
    "Persönliche Informationen": "Personal information", "Berufserfahrung": "Work experience",
    "Schul- und Berufsbildung": "Education and training", "Digitale Kompetenzen": "Digital skills",
    "Sonstiges": "Other", "Sprachkenntnisse": "Language skills", "Projekte": "Projects",
    "Zertifikate und Weiterbildungen": "Certificates and training", "Veröffentlichungen": "Publications",
    "Konferenzen und Seminare": "Conferences and seminars", "Mitgliedschaften und Netzwerke": "Memberships and networks",
    "Weitere Sprache": "Other language", "Verknüpfung mit hornet": "Link to hornet",
    "Eigenleistung (STAR)": "Own contribution (STAR)", "Projektreferenz (hornet)": "Project reference (hornet)",
    "Auswahlliste": "Selection list", "Eintrag einer Auswahlliste": "Entry of a selection list", "Geänderte Bezeichnungen": "Changed labels",
    "Angelegte Abteilungskürzel": "Added department codes",
    "Zahl": "Number", "JJJJ-MM oder JJJJ": "YYYY-MM or YYYY",
    "gleiche Person (ownerId), höchstens 49 weitere Versionen": "same person (ownerId), at most 49 further versions",
    "je genau zwei:": "exactly two each:", "de und en": "de and en",
    "Text": "Text", "Text, mehrzeilig": "Text, multi-line", "Datum/Zeit": "Date/time", "JJJJ-MM": "YYYY-MM",
    "ja / nein": "yes / no", "A1 bis C2": "A1 to C2", "eingebettet": "embedded", "Auswahl": "Choice",
    "Liste": "List", "Liste von Texten": "List of texts", "URL": "URL", "ObjectId": "ObjectId",
    "Legende": "Legend", "genau eins": "exactly one", "null oder eins": "zero or one",
    "eins oder mehrere": "one or more", "null, eins oder mehrere": "zero, one or more",
    "Verweis über Kennung": "Reference by ID", "eigene MongoDB-Sammlung": "MongoDB collection",
    "eingebettet im Profil": "embedded in the profile",
    "Primärschlüssel": "primary key", "Verweis": "reference", "eindeutig; bei Versionen": "unique; for versions",
    "ownerId und nameKey zusammen": "ownerId and nameKey together",
}

TYPES = {
    "Monat": "JJJJ-MM", "MonatOderJahr": "JJJJ-MM oder JJJJ", "Mehrzeilig": "Text, mehrzeilig", "Laufend": "ja / nein", "Sprachniveau": "A1 bis C2",
    "Link": "URL", "ObjectId": "ObjectId", "Kennung": "Text", "Zeitpunkt": "Datum/Zeit", "Listenname": "Text",
}

# Maße
WIDTH, ROW, HEAD, GAP = 270, 24, 46, 34
COL = [50, 450, 850, 1250, 1650]
TOP = 130

LINE = "#33485c"
COLORS = {  # Kopf, Titel, Untertitel
    "collection": ("#041a42", "#ffffff", "#b9cdec"),
    "embedded": ("#dce8f8", "#111a2e", "#4d607c"),
}

# Kardinalitäten: (mindestens, höchstens)
ONE, OPTIONAL, SOME, MANY = (1, 1), (0, 1), (1, "n"), (0, "n")


def ref(schema: dict) -> str:
    return schema["$ref"].split("/")[-1]


def type_label(schema: dict) -> str:
    if "$ref" in schema:
        return TYPES.get(ref(schema), "eingebettet")
    if "enum" in schema:
        return "Auswahl"
    if isinstance(schema["type"], list):
        return "Zahl"
    if schema["type"] == "array":
        return "Liste" if "$ref" in schema["items"] and ref(schema["items"]) not in TYPES else "Liste von Texten"
    return {"string": "Text", "boolean": "ja / nein", "integer": "Zahl", "object": "eingebettet"}[schema["type"]]


class Diagram:
    def __init__(self, lang: str):
        self.lang = lang
        self.boxes: dict[str, dict] = {}
        self.svg: list[str] = []

    def t(self, text: str) -> str:
        return escape(EN[text] if self.lang == "en" else text)

    # ------------------------------------------------------------ Kästen

    def box(self, key, x, y, title, sub, props, kind="embedded", keys=None) -> int:
        """Kasten vormerken, gibt die untere Kante zurück."""
        rows = [(name, type_label(schema), (keys or {}).get(name, "")) for name, schema in props.items()]
        height = HEAD + ROW * len(rows) + 8
        self.boxes[key] = {"x": x, "y": y, "h": height, "title": title, "sub": sub, "rows": rows, "kind": kind}
        return y + height

    def row_y(self, key: str, field: str) -> float:
        box = self.boxes[key]
        return box["y"] + HEAD + 4 + ROW * ([r[0] for r in box["rows"]].index(field) + .5)

    def draw_box(self, box: dict) -> None:
        x, y, h = box["x"], box["y"], box["h"]
        fill, ink, soft = COLORS[box["kind"]]
        self.svg += [
            f'<rect x="{x}" y="{y}" width="{WIDTH}" height="{h}" rx="6" fill="#fff"/>',
            f'<path d="M{x} {y + HEAD}V{y + 6}a6 6 0 0 1 6 -6H{x + WIDTH - 6}a6 6 0 0 1 6 6V{y + HEAD}Z" fill="{fill}"/>',
            f'<rect x="{x}" y="{y}" width="{WIDTH}" height="{h}" rx="6" fill="none" stroke="{LINE}" stroke-width="1.5"/>',
            f'<text x="{x + 12}" y="{y + 20}" font-size="15" font-weight="700" fill="{ink}">{self.t(box["title"])}</text>',
            f'<text x="{x + 12}" y="{y + 37}" font-size="12" fill="{soft}">{box["sub"]}</text>',
        ]
        for i, (name, kind, key) in enumerate(box["rows"]):
            base = y + HEAD + 4 + ROW * (i + .5) + 4.5
            badge = f'<tspan dx="7" font-size="11" fill="#a34d00">{key}</tspan>' if key else ""
            bold = ' font-weight="700"' if key else ""
            self.svg += [
                f'<text x="{x + 12}" y="{base}" font-size="13.5" fill="#111a2e"{bold}>{name}{badge}</text>',
                f'<text x="{x + WIDTH - 12}" y="{base}" font-size="12.5" fill="#55657a" text-anchor="end">{self.t(kind)}</text>',
            ]

    # ------------------------------------------------------------ Linien

    def symbol(self, x, y, dx, dy, card) -> None:
        """Krähenfuß, Strich oder Kreis am Linienende; (dx, dy) zeigt vom Kasten weg."""
        def stroke(along1, across1, along2, across2):
            self.svg.append(
                f'<path d="M{x + dx * along1 + dy * across1} {y + dy * along1 + dx * across1}'
                f'L{x + dx * along2 + dy * across2} {y + dy * along2 + dx * across2}" class="line"/>')

        least, most = card
        if most == "n":
            stroke(13, 0, 0, 8)
            stroke(13, 0, 0, -8)
            inner = 19
        else:
            stroke(8, -8, 8, 8)
            inner = 15
        if least:
            stroke(inner, -8, inner, 8)
        else:
            self.svg.append(f'<circle cx="{x + dx * (inner + 4)}" cy="{y + dy * (inner + 4)}" r="5" class="ring"/>')

    def relation(self, points, start, end, dashed=False) -> None:
        dash = ' stroke-dasharray="7 5"' if dashed else ""
        self.svg.append(f'<path d="M{"L".join(f"{x} {y}" for x, y in points)}" class="line"{dash}/>')
        sign = lambda v: (v > 0) - (v < 0)
        for (x, y), (u, v), card in ((points[0], points[1], start), (points[-1], points[-2], end)):
            self.symbol(x, y, sign(u - x), sign(v - y), card)

    def fan(self, source: str, targets: dict, side: int) -> None:
        """Linien von den Feldern eines Kastens zu den Kästen daneben, ohne Kreuzungen.

        targets: {Feld: (Kasten, Kardinalität)}, side: 1 = rechts, -1 = links
        """
        start = self.boxes[source]["x"] + (WIDTH if side > 0 else 0)
        lines = [(self.row_y(source, field), self.boxes[key], card) for field, (key, card) in targets.items()]
        up = [line for line in lines if line[1]["y"] + HEAD / 2 < line[0]]
        down = [line for line in reversed(lines) if line not in up]
        for group in (up, down):
            for i, (y, box, card) in enumerate(group):
                bend, end_y = start + side * (36 + i * 12), box["y"] + HEAD / 2
                end = box["x"] + (0 if side > 0 else WIDTH)
                self.relation([(start, y), (bend, y), (bend, end_y), (end, end_y)], ONE, card)

    def note(self, x, y, text) -> None:
        self.svg.append(f'<text x="{x}" y="{y}" font-size="13" fill="{LINE}" text-anchor="middle">{self.t(text)}</text>')

    # ------------------------------------------------------------ Aufbau

    def render(self) -> str:
        cv = DEFS["Lebenslauf"]["properties"]
        missing = set(cv) ^ {*LEFT, *RIGHT}
        if missing:
            raise SystemExit(f"LEFT/RIGHT passen nicht zum Lebenslauf: {', '.join(sorted(missing))}")
        props = lambda name: DEFS[name]["properties"]
        is_list = lambda key: cv[key].get("type") == "array"

        bottom = max(
            self.box("profile", COL[0], TOP, "Profil (Standardversion)", f'{self.t("Sammlung")} profiles',
                     props("Profil"), "collection", {"_id": "PK", "ownerId": "UK"}),
            self.box("version", COL[2], TOP, "Weitere Profilversion", f'{self.t("Sammlung")} profile_versions',
                     props("Profilversion"), "collection", {"_id": "PK", "ownerId": "FK, UK", "nameKey": "UK"}),
        )
        top = bottom + 70

        height = 0
        for x, keys in ((COL[0], LEFT), (COL[2], RIGHT)):
            y = top
            for key in keys:
                schema = cv[key]
                target = schema["items"] if is_list(key) else schema
                target = DEFS[ref(target)] if "$ref" in target else target
                title = schema.get("title") or target["title"]
                y = self.box(key, x, y, title, key + ("[ ]" if is_list(key) else ""), target["properties"]) + GAP
            height = max(height, y + 10)
        self.box("cv", COL[1], top + 330, "Lebenslauf", self.t("Sprachfassung de oder en"), cv)

        y = self.box("language", COL[3], top, "Weitere Sprache", "languages.other[ ]", props("Fremdsprache")) + GAP
        hornet_y = y
        y = self.box("hornet", COL[3], y, "Verknüpfung mit hornet", "projects[ ].hornet", props("HornetVerknuepfung"),
                     keys={"id": "FK"}) + GAP
        self.box("star", COL[3], y, "Eigenleistung (STAR)", "projects[ ].star", props("Eigenleistung"))
        self.box("reference", COL[4], hornet_y, "Projektreferenz (hornet)", f'{self.t("Sammlung")} project_references',
                 props("Projektreferenz"), "collection", {"_id": "PK", "refnr": "UK"})

        # Einstellungen der Admins zu den Referenzen, darunter die Legende
        y = self.boxes["reference"]["y"] + self.boxes["reference"]["h"] + 80
        settings = f'{self.t("Sammlung")} reference_settings'
        y = self.box("list", COL[4], y, "Auswahlliste", settings, props("Auswahlliste"), "collection", {"_id": "PK"}) + 70
        y = self.box("entry", COL[4], y, "Eintrag einer Auswahlliste", "eintraege[ ]", props("Listeneintrag")) + GAP
        y = self.box("labels", COL[4], y, "Geänderte Bezeichnungen", settings, props("Feldbezeichnungen"), "collection", {"_id": "PK"}) + GAP
        legend_y = self.box("codes", COL[4], y, "Angelegte Abteilungskürzel", settings, props("Abteilungskuerzel"), "collection", {"_id": "PK"}) + 60

        section = lambda key: (key, MANY if is_list(key) else OPTIONAL)
        self.fan("cv", {key: section(key) for key in LEFT}, -1)
        self.fan("cv", {key: section(key) for key in RIGHT}, 1)
        self.fan("languages", {"other": ("language", MANY)}, 1)
        self.fan("projects", {"hornet": ("hornet", OPTIONAL), "star": ("star", OPTIONAL)}, 1)
        self.relation([(COL[3] + WIDTH, self.row_y("hornet", "id")), (COL[4], self.row_y("reference", "_id"))], MANY, OPTIONAL, dashed=True)

        middle = COL[4] + WIDTH / 2
        below = lambda key: self.boxes[key]["y"] + self.boxes[key]["h"]
        self.relation([(middle, below("reference")), (middle, self.boxes["list"]["y"])], MANY, SOME, dashed=True)
        self.relation([(middle, below("list")), (middle, self.boxes["entry"]["y"])], ONE, SOME)

        y = self.row_y("profile", "ownerId")
        self.relation([(COL[0] + WIDTH, y), (COL[2], y)], OPTIONAL, MANY, dashed=True)
        self.note((COL[0] + WIDTH + COL[2]) / 2, y - 9, "gleiche Person (ownerId), höchstens 49 weitere Versionen")
        cv_top, middle = self.boxes["cv"]["y"], COL[1] + WIDTH / 2
        for key, edge, x in (("profile", COL[0] + WIDTH, middle - 65), ("version", COL[2], middle + 65)):
            y = (self.row_y(key, "de") + self.row_y(key, "en")) / 2
            self.relation([(edge, y), (x, y), (x, cv_top)], OPTIONAL, SOME)
        self.note(middle, cv_top - 120, "je genau zwei:")
        self.note(middle, cv_top - 102, "de und en")

        for box in self.boxes.values():
            self.draw_box(box)
        height = max(height, self.legend(COL[4], legend_y) + 40)

        width = COL[4] + WIDTH + 50
        title = self.t("Datenmodell firefly-ARC")
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" lang="{self.lang}" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" font-family="Inter, \'Segoe UI\', Arial, sans-serif">\n<title>{title}</title>\n'
            f'<style>.line{{fill:none;stroke:{LINE};stroke-width:1.6}}.ring{{fill:#fff;stroke:{LINE};stroke-width:1.6}}'
            f'.key{{font-size:13.5px;fill:#111a2e}}</style>\n<rect width="100%" height="100%" fill="#f7f9fc"/>\n'
            f'<text x="{COL[0]}" y="62" font-size="28" font-weight="700" fill="#111a2e">{title}</text>\n'
            f'<text x="{COL[0]}" y="90" font-size="15" fill="#55657a">{self.t("ER-Diagramm in Krähenfuß-Notation")}</text>\n'
            + "\n".join(self.svg) + "\n</svg>\n"
        )

    def legend(self, x: int, y: int) -> float:
        """Gibt die untere Kante zurück."""
        add = self.svg.append
        label = lambda at, text, dx=78: add(f'<text x="{x + dx}" y="{at + 5}" class="key">{self.t(text)}</text>')
        add(f'<text x="{x}" y="{y}" font-size="15" font-weight="700" fill="#111a2e">{self.t("Legende")}</text>')
        y += 28
        for card, text in ((ONE, "genau eins"), (OPTIONAL, "null oder eins"), (SOME, "eins oder mehrere"), (MANY, "null, eins oder mehrere")):
            add(f'<path d="M{x} {y}H{x + 60}" class="line"/><path d="M{x + 60} {y - 11}V{y + 11}" stroke="{LINE}" stroke-width="4"/>')
            self.symbol(x + 60, y, -1, 0, card)
            label(y, text)
            y += 30
        add(f'<path d="M{x} {y}H{x + 60}" class="line" stroke-dasharray="7 5"/>')
        label(y, "Verweis über Kennung")
        for kind, text in (("collection", "eigene MongoDB-Sammlung"), ("embedded", "eingebettet im Profil")):
            y += 30
            add(f'<rect x="{x}" y="{y - 9}" width="60" height="18" rx="4" fill="{COLORS[kind][0]}" stroke="{LINE}"/>')
            label(y, text)
        y += 10
        for key, text in (("PK", "Primärschlüssel"), ("FK", "Verweis"), ("UK", "eindeutig; bei Versionen"), ("", "ownerId und nameKey zusammen")):
            y += 22
            add(f'<text x="{x}" y="{y + 5}" class="key" font-weight="700">{key}</text>')
            label(y, text, 30)
        return y


for language in ("de", "en"):
    path = OUTPUT / f"datenmodell-{language}.svg"
    path.write_text(Diagram(language).render(), encoding="utf-8")
    print(path.relative_to(ROOT))

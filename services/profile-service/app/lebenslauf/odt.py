"""Lebenslauf als OpenDocument-Text (.odt), ohne Zusatzpakete erzeugt.

Bewusst einfach aufgebaut, damit er sich in LibreOffice und Word gut weiterbearbeiten lässt: benannte
Absatzvorlagen, der Zeitraum steht per Tabulator vor dem Eintrag.
"""

import io
import zipfile
from datetime import datetime, timezone
from xml.sax.saxutils import escape, quoteattr

from . import models, photo

MIME = "application/vnd.oasis.opendocument.text"
NAMESPACES = " ".join(f'xmlns:{prefix}="{uri}"' for prefix, uri in {
    **{p: f"urn:oasis:names:tc:opendocument:xmlns:{n}:1.0" for p, n in {
        "office": "office", "style": "style", "text": "text", "table": "table", "draw": "drawing", "meta": "meta",
        "fo": "xsl-fo-compatible", "svg": "svg-compatible"}.items()},
    "xlink": "http://www.w3.org/1999/xlink",
    "dc": "http://purl.org/dc/elements/1.1/",
}.items())
XML_HEAD = '<?xml version="1.0" encoding="UTF-8"?>'

ACCENT = "#0d55b8"
DATE_COLUMN = 3.9   # cm
LABEL_COLUMN = 2.3
WIDTH = 18.2        # A4 abzüglich Seitenränder


def _paragraph_style(name: str, title: str, paragraph="", text="", parent="Standard", extra="") -> str:
    return (f'<style:style style:name="{name}" style:display-name="{title}" style:family="paragraph" style:parent-style-name="{parent}"{extra}>'
            f"<style:paragraph-properties {paragraph}/><style:text-properties {text}/></style:style>")


def _hanging(name: str, title: str, left: float, hang: float, paragraph="", text="") -> str:
    """Absatz, vor dem links eine Angabe steht: Tabulator genau am Einzug."""
    return (f'<style:style style:name="{name}" style:display-name="{title}" style:family="paragraph" style:parent-style-name="Standard">'
            f'<style:paragraph-properties fo:margin-left="{left}cm" fo:text-indent="-{hang}cm" {paragraph}>'
            f'<style:tab-stops><style:tab-stop style:position="0cm"/></style:tab-stops></style:paragraph-properties>'
            f"<style:text-properties {text}/></style:style>")


def _list_style(name: str, left: float) -> str:
    return (f'<text:list-style style:name="{name}"><text:list-level-style-bullet text:level="1" text:bullet-char="•">'
            '<style:list-level-properties text:list-level-position-and-space-mode="label-alignment">'
            f'<style:list-level-label-alignment text:label-followed-by="listtab" text:list-tab-stop-position="{left + .5}cm" '
            f'fo:text-indent="-0.4cm" fo:margin-left="{left + .5}cm"/></style:list-level-properties>'
            "</text:list-level-style-bullet></text:list-style>")


INDENT = f'fo:margin-left="{DATE_COLUMN}cm"'
KEEP = 'fo:keep-with-next="always"'
BOLD = 'fo:font-weight="bold"'

STYLES = f"""{XML_HEAD}
<office:document-styles {NAMESPACES} office:version="1.3">
<office:font-face-decls><style:font-face style:name="Arial" svg:font-family="Arial" style:font-family-generic="swiss"/></office:font-face-decls>
<office:styles>
<style:default-style style:family="paragraph"><style:paragraph-properties fo:orphans="2" fo:widows="2"/>
<style:text-properties style:font-name="Arial" fo:font-size="10pt" fo:color="#222222" fo:language="@LANG@" fo:country="@COUNTRY@"/></style:default-style>
<style:style style:name="Standard" style:family="paragraph" style:class="text"><style:paragraph-properties fo:line-height="120%"/></style:style>
{_paragraph_style("Name", "Name", "", f'fo:font-size="20pt" {BOLD} fo:color="{ACCENT}"')}
{_paragraph_style("Position", "Position", "", f'fo:font-size="11.5pt" {BOLD} fo:color="#444444"')}
{_paragraph_style("Fakten", "Fakten", 'fo:margin-top="0.15cm"', 'fo:font-size="9pt" fo:color="#444444"')}
{_paragraph_style("Kopflinie", "Kopflinie", f'fo:border-bottom="1.5pt solid {ACCENT}"', 'fo:font-size="5pt"')}
{_paragraph_style("Heading_20_1", "Heading 1", f'fo:margin-top="0.5cm" fo:margin-bottom="0.1cm" fo:padding-bottom="0.08cm" fo:border-bottom="0.75pt solid #c9d6ec" {KEEP}',
                  f'fo:font-size="10pt" {BOLD} fo:color="{ACCENT}" fo:text-transform="uppercase" fo:letter-spacing="0.03cm"', extra=' style:default-outline-level="1"')}
{_hanging("Eintrag", "Eintrag", DATE_COLUMN, DATE_COLUMN, f'fo:margin-top="0.25cm" {KEEP}')}
{_paragraph_style("Eintrag_20_Zusatz", "Eintrag Zusatz", f"{INDENT} {KEEP}", 'fo:color="#333333"')}
{_paragraph_style("Eintrag_20_Detail", "Eintrag Detail", f"{INDENT} {KEEP}", 'fo:font-size="9pt" fo:color="#666666"')}
{_paragraph_style("Eintrag_20_Text", "Eintrag Text", f'{INDENT} fo:margin-top="0.1cm"')}
{_hanging("Eigenleistung", "Eigenleistung", DATE_COLUMN + LABEL_COLUMN, LABEL_COLUMN, 'fo:margin-top="0.1cm"')}
{_paragraph_style("Eigenleistung_20_Text", "Eigenleistung Text", f'fo:margin-left="{DATE_COLUMN + LABEL_COLUMN}cm"')}
{_paragraph_style("Text", "Text", 'fo:margin-bottom="0.1cm"')}
{_paragraph_style("Aufzaehlung", "Aufzählung")}
{_paragraph_style("Legende", "Legende", 'fo:margin-top="0.15cm"', 'fo:font-size="8pt" fo:color="#666666"')}
{_paragraph_style("Zelle", "Zelle", 'fo:text-align="center"', f'fo:font-size="9pt" {BOLD}')}
{_paragraph_style("Zelle_20_links", "Zelle links", "", f'fo:font-size="9pt" {BOLD}')}
{_paragraph_style("Zelle_20_Kopf", "Zelle Kopf", 'fo:text-align="center"', f'fo:font-size="8pt" {BOLD} fo:color="{ACCENT}"')}
{_paragraph_style("Zelle_20_Notiz", "Zelle Notiz", "", 'fo:font-size="9pt" fo:font-style="italic" fo:color="#555555"')}
<style:style style:name="Zeitraum" style:family="text"><style:text-properties fo:font-size="9pt" fo:font-weight="normal" fo:color="#555555"/></style:style>
<style:style style:name="Titel" style:family="text"><style:text-properties fo:font-size="10.5pt" {BOLD}/></style:style>
<style:style style:name="Fett" style:family="text"><style:text-properties {BOLD}/></style:style>
<style:style style:name="Kursiv" style:family="text"><style:text-properties fo:font-style="italic"/></style:style>
<style:style style:name="Grau" style:family="text"><style:text-properties fo:color="#6b6b6b"/></style:style>
<style:style style:name="Internet_20_link" style:display-name="Internet Link" style:family="text"><style:text-properties fo:color="{ACCENT}"/></style:style>
{_list_style("Liste", 0)}{_list_style("Liste_20_Eintrag", DATE_COLUMN)}{_list_style("Liste_20_Eigenleistung", DATE_COLUMN + LABEL_COLUMN)}
</office:styles>
<office:automatic-styles><style:page-layout style:name="A4"><style:page-layout-properties fo:page-width="21cm" fo:page-height="29.7cm" style:print-orientation="portrait" fo:margin-top="1.4cm" fo:margin-bottom="1.6cm" fo:margin-left="1.4cm" fo:margin-right="1.4cm"/></style:page-layout></office:automatic-styles>
<office:master-styles><style:master-page style:name="Standard" style:page-layout-name="A4"/></office:master-styles>
</office:document-styles>"""

CELL_BORDER = 'fo:border="0.5pt solid #d5dbe6" fo:padding="0.1cm" style:vertical-align="middle"'
AUTOMATIC_STYLES = f"""<office:automatic-styles>
<style:style style:name="Tabelle" style:family="table"><style:table-properties style:width="{WIDTH}cm" table:align="left" fo:margin-top="0.1cm"/></style:style>
<style:style style:name="Zelle.Kopf" style:family="table-cell"><style:table-cell-properties {CELL_BORDER} fo:background-color="#e3effb"/></style:style>
<style:style style:name="Zelle.Text" style:family="table-cell"><style:table-cell-properties {CELL_BORDER}/></style:style>
<style:style style:name="Zelle.Leer" style:family="table-cell"><style:table-cell-properties fo:border="none" fo:padding="0cm"/></style:style>
<style:style style:name="Zeile" style:family="table-row"><style:table-row-properties fo:keep-together="always"/></style:style>
<style:style style:name="Foto" style:family="graphic"><style:graphic-properties style:vertical-pos="top" style:vertical-rel="baseline"/></style:style>
@COLUMNS@
</office:automatic-styles>"""


def _spans(runs: list[models.Run], style="") -> str:
    parts = []
    for run in runs:
        text = escape(run.text)
        for wanted, name in ((run.bold, "Fett"), (run.italic, "Kursiv"), (run.muted, "Grau")):
            if wanted:
                text = f'<text:span text:style-name="{name}">{text}</text:span>'
        if run.href:
            text = (f'<text:a xlink:type="simple" xlink:href={quoteattr(run.href)} text:style-name="Internet_20_link" '
                    f'text:visited-style-name="Internet_20_link">{text}</text:a>')
        parts.append(text)
    text = "".join(parts)
    return f'<text:span text:style-name="{style}">{text}</text:span>' if style and text else text


def _p(style: str, content: str) -> str:
    return f'<text:p text:style-name="{style}">{content}</text:p>'


class _Writer:
    """Baut den Textkörper und merkt sich die Spaltenbreiten der Tabellen."""

    def __init__(self):
        self.columns: list[str] = []

    def _columns(self, widths: list[float]) -> str:
        out = ""
        for width in widths:
            name = f"Spalte{len(self.columns) + 1}"
            self.columns.append(f'<style:style style:name="{name}" style:family="table-column">'
                                f'<style:table-column-properties style:column-width="{width:.2f}cm"/></style:style>')
            out += f'<table:table-column table:style-name="{name}"/>'
        return out

    def table(self, table: models.Table) -> str:
        grid = table.grid()
        count = len(grid[0])
        first = WIDTH * .22 if count > 1 else WIDTH
        rows = []
        for y, line in enumerate(grid):
            cells = ""
            for x, cell in enumerate(line):
                if cell is None:
                    cells += "<table:covered-table-cell/>"
                    continue
                head = y < table.head
                style = "Zelle_20_Kopf" if head else "Zelle_20_Notiz" if cell.note else "Zelle_20_links" if cell.head else "Zelle"
                spans = (f' table:number-columns-spanned="{min(cell.colspan, count - x)}" table:number-rows-spanned="{min(cell.rowspan, len(grid) - y)}"'
                         if cell.colspan > 1 or cell.rowspan > 1 else "")
                cells += (f'<table:table-cell table:style-name="Zelle.{"Kopf" if head else "Text"}" office:value-type="string"{spans}>'
                          f"{_p(style, escape(cell.text))}</table:table-cell>")
            rows.append(f'<table:table-row table:style-name="Zeile">{cells}</table:table-row>')
        head, body = "".join(rows[:table.head]), "".join(rows[table.head:])
        head = f"<table:table-header-rows>{head}</table:table-header-rows>" if head else ""
        columns = self._columns([first] + [(WIDTH - first) / (count - 1)] * (count - 1) if count > 1 else [WIDTH])
        return f'<table:table table:style-name="Tabelle">{columns}{head}{body}</table:table>'

    def header(self, doc: models.Document, picture: bool) -> str:
        text = _p("Name", escape(doc.name))
        if doc.job:
            text += _p("Position", escape(doc.job))
        text += "".join(_p("Fakten", _spans(fact)) for fact in doc.facts)
        if picture:
            image = (f'<draw:frame draw:style-name="Foto" draw:name="Foto" text:anchor-type="as-char" svg:width="{photo.WIDTH_MM / 10}cm" '
                     f'svg:height="{photo.HEIGHT_MM / 10}cm"><draw:image xlink:href="Pictures/foto.jpg" xlink:type="simple" xlink:show="embed" '
                     'xlink:actuate="onLoad"/></draw:frame>')
            column = photo.WIDTH_MM / 10 + .6
            cells = "".join(f'<table:table-cell table:style-name="Zelle.Leer" office:value-type="string">{content}</table:table-cell>'
                            for content in (_p("Standard", image), text))
            text = (f'<table:table table:style-name="Tabelle">{self._columns([column, WIDTH - column])}'
                    f"<table:table-row>{cells}</table:table-row></table:table>")
        return text + _p("Kopflinie", "")

    def content(self, block, style: str, list_style: str) -> str:
        """Absatz oder Aufzählung."""
        if isinstance(block, models.Paragraph):
            return _p("Legende" if block.small else style, _spans(block.runs))
        items = "".join(f"<text:list-item>{_p('Aufzaehlung', _spans(item))}</text:list-item>" for item in block.items)
        return f'<text:list text:style-name="{list_style}">{items}</text:list>' if items else ""

    def labeled(self, block: models.Labeled) -> str:
        out = ""
        for row in block.rows:
            label = f'<text:span text:style-name="Zeitraum">{escape(row.label)}</text:span><text:tab/>'
            content = list(row.content)
            # Der erste Absatz steht neben der Beschriftung, eine Aufzählung beginnt darunter
            first = _spans(content.pop(0).runs) if content and isinstance(content[0], models.Paragraph) else ""
            out += _p("Eigenleistung", label + first)
            out += "".join(self.content(part, "Eigenleistung_20_Text", "Liste_20_Eigenleistung") for part in content)
        return out

    def entry(self, entry: models.Entry) -> str:
        lines = [(runs, style, span) for runs, style, span in (
            (entry.title, "", "Titel"), (entry.sub, "Eintrag_20_Zusatz", ""), (entry.meta, "Eintrag_20_Detail", "")) if runs]
        first = _spans(lines[0][0], lines[0][2]) if lines else ""
        when = f'<text:span text:style-name="Zeitraum">{escape(entry.when)}</text:span>' if entry.when else ""
        out = _p("Eintrag", f"{when}<text:tab/>{first}")
        out += "".join(_p(style, _spans(runs)) for runs, style, _ in lines[1:])
        for part in entry.body:
            out += self.labeled(part) if isinstance(part, models.Labeled) else self.content(part, "Eintrag_20_Text", "Liste_20_Eintrag")
        return out

    def block(self, block) -> str:
        match block:
            case models.Entry():
                return self.entry(block)
            case models.Table():
                return self.table(block)
            case models.Labeled():
                return self.labeled(block)
            case _:
                return self.content(block, "Text", "Liste")

    def section(self, section: models.Section) -> str:
        heading = f'<text:h text:style-name="Heading_20_1" text:outline-level="1">{escape(section.title)}</text:h>'
        return heading + "".join(map(self.block, section.blocks))


def _meta(doc: models.Document) -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return (f'{XML_HEAD}<office:document-meta {NAMESPACES} office:version="1.3"><office:meta><meta:generator>firefly-ARC</meta:generator>'
            f"<dc:title>{escape(f'{doc.title} {doc.name}'.strip())}</dc:title><dc:creator>{escape(doc.name)}</dc:creator>"
            f"<meta:creation-date>{now}</meta:creation-date><dc:date>{now}</dc:date><dc:language>{doc.lang}</dc:language>"
            "</office:meta></office:document-meta>")


def _manifest(files: dict[str, bytes | str]) -> str:
    types = {"xml": "text/xml", "jpg": "image/jpeg"}
    entries = "".join(f'<manifest:file-entry manifest:full-path="{name}" manifest:media-type="{types[name.rsplit(".", 1)[1]]}"/>' for name in files)
    return (f'{XML_HEAD}<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.3">'
            f'<manifest:file-entry manifest:full-path="/" manifest:version="1.3" manifest:media-type="{MIME}"/>{entries}</manifest:manifest>')


def render(doc: models.Document) -> bytes:
    picture = photo.jpeg(doc.photo)
    writer = _Writer()
    body = writer.header(doc, bool(picture)) + "".join(map(writer.section, doc.sections))
    files: dict[str, bytes | str] = {
        "content.xml": f'{XML_HEAD}<office:document-content {NAMESPACES} office:version="1.3">'
                       + AUTOMATIC_STYLES.replace("@COLUMNS@", "".join(writer.columns))
                       + f"<office:body><office:text>{body}</office:text></office:body></office:document-content>",
        "styles.xml": STYLES.replace("@LANG@", doc.lang).replace("@COUNTRY@", {"de": "DE", "en": "GB"}[doc.lang]),
        "meta.xml": _meta(doc),
    }
    if picture:
        files["Pictures/foto.jpg"] = picture
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        # Muss als Erstes und unkomprimiert in der Datei stehen
        z.writestr("mimetype", MIME, zipfile.ZIP_STORED)
        for name, content in files.items():
            z.writestr(name, content)
        z.writestr("META-INF/manifest.xml", _manifest(files))
    return buf.getvalue()

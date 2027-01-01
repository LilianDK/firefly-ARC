"""Tabelle als OpenDocument-Tabelle (.ods) für LibreOffice und Excel, ohne Zusatzpakete erzeugt.

Die Kopfzeile bleibt beim Blättern stehen und hat Filterknöpfe. Zahlen sind echte Zahlen, alles andere ist Text,
eine Eingabe wie „=1+1“ wird also nie zur Formel.
"""

import re
from xml.sax.saxutils import escape, quoteattr

from ..opendocument import NAMESPACES, XML_HEAD, package

MIME = "application/vnd.oasis.opendocument.spreadsheet"
# In XML verboten, gelangt aber per Kopieren und Einfügen in Formulare
_CONTROL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")

STYLES = f"""{XML_HEAD}
<office:document-styles {NAMESPACES} office:version="1.3"><office:styles>
<style:default-style style:family="table-cell"><style:text-properties style:font-name="Arial" fo:font-family="Arial" fo:font-size="10pt"/></style:default-style>
<style:style style:name="Default" style:family="table-cell"/>
</office:styles></office:document-styles>"""

# Feste Zeilenhöhe: Lange Texte würden eine Zeile sonst über den ganzen Bildschirm ziehen
AUTOMATIC_STYLES = """<style:style style:name="Kopf" style:family="table-cell" style:parent-style-name="Default">
<style:table-cell-properties fo:background-color="#e3effb" fo:border-bottom="0.75pt solid #0d55b8" fo:wrap-option="wrap" style:vertical-align="middle"/><style:text-properties fo:font-weight="bold"/></style:style>
<style:style style:name="Zelle" style:family="table-cell" style:parent-style-name="Default"><style:table-cell-properties fo:wrap-option="wrap" style:vertical-align="top"/></style:style>
<style:style style:name="Kopfzeile" style:family="table-row"><style:table-row-properties style:row-height="1cm" style:use-optimal-row-height="false"/></style:style>
<style:style style:name="Zeile" style:family="table-row"><style:table-row-properties style:row-height="1.8cm" style:use-optimal-row-height="false"/></style:style>"""


def _settings(sheet: str) -> str:
    """Erste Zeile fixieren."""
    items = "".join(f'<config:config-item config:name="{name}" config:type="{kind}">{value}</config:config-item>' for name, kind, value in (
        ("VerticalSplitMode", "short", 2), ("VerticalSplitPosition", "int", 1), ("ActiveSplitRange", "short", 2), ("PositionBottom", "int", 1)))
    return (f'{XML_HEAD}<office:document-settings {NAMESPACES} office:version="1.3"><office:settings><config:config-item-set config:name="ooo:view-settings" '
            'xmlns:ooo="http://openoffice.org/2004/office"><config:config-item-map-indexed config:name="Views"><config:config-item-map-entry>'
            f'<config:config-item-map-named config:name="Tables"><config:config-item-map-entry config:name={quoteattr(sheet)}>{items}'
            "</config:config-item-map-entry></config:config-item-map-named></config:config-item-map-entry></config:config-item-map-indexed>"
            "</config:config-item-set></office:settings></office:document-settings>")


def _paragraph(line: str) -> str:
    """Eine Zeile Text. Mehrere Leerzeichen und Tabulatoren brauchen eigene Elemente, sonst fallen sie zusammen."""
    text = re.sub(r"^ | {2,}", lambda m: f'<text:s text:c="{len(m[0])}"/>', escape(line)).replace("\t", "<text:tab/>")
    return f"<text:p>{text}</text:p>"


def _cell(value: str | int | float | None, style: str) -> str:
    if value is None or value == "":
        return f'<table:table-cell table:style-name="{style}"/>'
    if isinstance(value, (int, float)):
        return f'<table:table-cell table:style-name="{style}" office:value-type="float" office:value="{value}"><text:p>{value:.15g}</text:p></table:table-cell>'
    text = "".join(map(_paragraph, _CONTROL.sub("", value).splitlines()))
    return f'<table:table-cell table:style-name="{style}" office:value-type="string">{text}</table:table-cell>'


def _column_name(index: int) -> str:
    """0 -> A, 25 -> Z, 26 -> AA."""
    name = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        name = chr(65 + rest) + name
    return name


def render(sheet: str, heads: list[str], widths: list[float], rows: list[list]) -> bytes:
    """``sheet``: Name des Tabellenblatts, ``widths``: Spaltenbreiten in cm."""
    styles = "".join(f'<style:style style:name="Spalte{i}" style:family="table-column"><style:table-column-properties style:column-width="{width}cm"/></style:style>'
                     for i, width in enumerate(widths))
    columns = "".join(f'<table:table-column table:style-name="Spalte{i}" table:default-cell-style-name="Zelle"/>' for i in range(len(widths)))

    def line(values: list, row_style: str, cell_style: str) -> str:
        return f'<table:table-row table:style-name="{row_style}">{"".join(_cell(v, cell_style) for v in values)}</table:table-row>'

    body = "".join(line(row, "Zeile", "Zelle") for row in rows)
    target = f"'{sheet}'.A1:'{sheet}'.{_column_name(len(heads) - 1)}{len(rows) + 1}"
    content = (f'{XML_HEAD}<office:document-content {NAMESPACES} office:version="1.3"><office:automatic-styles>{AUTOMATIC_STYLES}{styles}</office:automatic-styles>'
               f'<office:body><office:spreadsheet><table:table table:name={quoteattr(sheet)}>{columns}'
               f'<table:table-header-rows>{line(heads, "Kopfzeile", "Kopf")}</table:table-header-rows>{body}</table:table>'
               f'<table:database-ranges><table:database-range table:name="__Anonymous_Sheet_DB__0" table:target-range-address={quoteattr(target)} table:display-filter-buttons="true"/></table:database-ranges>'
               "</office:spreadsheet></office:body></office:document-content>")
    return package(MIME, {"content.xml": content, "styles.xml": STYLES, "settings.xml": _settings(sheet)})

"""Steckbrief einer Referenz als Word-Datei (.docx), ohne Zusatzpakete erzeugt."""

import io
import zipfile
from xml.sax.saxutils import escape

from .formatierung import fmt_volumen, fmt_zeitraum
from .labels import KEIN_KRITIS, STANDARD_KLASSIFIZIERUNG

ACCENT = "0B5CAD"
MUTED = "4A5F80"
FONT = '<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>'

# Freitexte unter den Eckdaten: Feld -> Überschrift
SECTIONS = {
    "beschreibung": "Projektbeschreibung",
    "situation": "Ausgangssituation des Kunden",
    "herausforderungen": "Herausforderungen",
    "loesung": "Lösung",
    "sonstiges": "Sonstiges",
}

XML_HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
PACKAGE_RELS = "http://schemas.openxmlformats.org/package/2006/relationships"
REL_TYPES = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

CONTENT_TYPES = f"""{XML_HEAD}
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>"""
RELS = f"""{XML_HEAD}
<Relationships xmlns="{PACKAGE_RELS}">
<Relationship Id="rId1" Type="{REL_TYPES}/officeDocument" Target="word/document.xml"/>
</Relationships>"""

DOCUMENT_START = (
    XML_HEAD
    + '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
    + f'xmlns:r="{REL_TYPES}"><w:body>'
)
DOCUMENT_END = (
    '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'   # A4, 2 cm Rand
    '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr>'
    "</w:body></w:document>"
)
PAGE_BREAK = '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'


def _run(text: str, bold=False, size=22, color=None, caps=False) -> str:
    props = FONT
    props += "<w:b/>" if bold else ""
    props += "<w:caps/>" if caps else ""
    props += f'<w:color w:val="{color}"/>' if color else ""
    props += f'<w:sz w:val="{size}"/>'
    parts = escape(text).split("\n")
    body = '<w:br/>'.join(f'<w:t xml:space="preserve">{p}</w:t>' for p in parts)
    return f"<w:r><w:rPr>{props}</w:rPr>{body}</w:r>"


def _p(*runs: str, after=120, before=0) -> str:
    return f'<w:p><w:pPr><w:spacing w:before="{before}" w:after="{after}"/></w:pPr>{"".join(runs)}</w:p>'


def _link(text: str, rid: str, size=20) -> str:
    props = f'{FONT}<w:color w:val="{ACCENT}"/><w:u w:val="single"/><w:sz w:val="{size}"/>'
    return f'<w:hyperlink r:id="{rid}"><w:r><w:rPr>{props}</w:rPr><w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:hyperlink>'


def _facts(r: dict) -> list[tuple[str, str]]:
    """Eckdaten oben im Steckbrief. Leere Angaben entfallen."""
    facts = [
        ("Zeitraum", fmt_zeitraum(r)),
        ("Volumen", fmt_volumen(r)),
        ("Informationsklassifizierung", _klassifizierung(r)),
        ("Informationsquelle", r.get("abteilung")),
        ("KRITIS-Sektor", r.get("kritis") or KEIN_KRITIS),
        ("Themen", ", ".join(r.get("themen") or [])),
    ]
    return [(label, value) for label, value in facts if value]


def _klassifizierung(r: dict) -> str:
    return r.get("klassifizierung") or STANDARD_KLASSIFIZIERUNG


def _page(r: dict, link_id: str) -> str:
    """Absätze eines Steckbriefs."""
    body = []
    if r.get("refnr"):
        body.append(_p(_run(r["refnr"], size=18, color=MUTED), after=40))
    body.append(_p(_run(r["name"], bold=True, size=36), after=60))
    body.append(_p(_run(r["kunde"], size=24, color=MUTED), after=240))
    for label, value in _facts(r):
        body.append(_p(_run(f"{label}: ", bold=True, size=20), _run(value, size=20), after=40))
    if r.get("sharepoint"):
        body.append(_p(_run("SharePoint: ", bold=True, size=20), _link(r["sharepoint"], link_id), after=40))
    for key, title in SECTIONS.items():
        text = (r.get(key) or "").strip()
        if text:
            body.append(_p(_run(title, bold=True, size=20, color=ACCENT, caps=True), before=240, after=60))
            body.append(_p(_run(text)))
    footer = f"Klassifizierung: {_klassifizierung(r)} · erstellt mit firefly-ARC"
    body.append(_p(_run(footer, size=16, color=MUTED), before=360))
    return "".join(body)


def _link_target(link_id: str, url: str) -> str:
    target = escape(url, {'"': "&quot;"})
    return (f'<Relationship Id="{link_id}" Type="{REL_TYPES}/hyperlink" '
            f'Target="{target}" TargetMode="External"/>')


def steckbriefe_docx(refs: list[dict]) -> bytes:
    """Eine Word-Datei mit einem Steckbrief je Seite."""
    pages, links = [], []
    for i, r in enumerate(refs):
        link_id = f"rIdSP{i}"
        pages.append(_page(r, link_id))
        if r.get("sharepoint"):
            links.append(_link_target(link_id, r["sharepoint"]))
    files = {
        "[Content_Types].xml": CONTENT_TYPES,
        "_rels/.rels": RELS,
        "word/document.xml": DOCUMENT_START + PAGE_BREAK.join(pages) + DOCUMENT_END,
        "word/_rels/document.xml.rels": XML_HEAD + f'<Relationships xmlns="{PACKAGE_RELS}">' + "".join(links) + "</Relationships>",
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, content in files.items():
            z.writestr(name, content)
    return buf.getvalue()

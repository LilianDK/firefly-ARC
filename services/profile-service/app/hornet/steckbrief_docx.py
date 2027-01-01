"""Steckbrief einer Referenz als Word-Datei (.docx), ohne Zusatzpakete erzeugt."""

import io
import zipfile
from collections.abc import Callable
from xml.sax.saxutils import escape

from .formatierung import fmt_volumen, fmt_zeitraum

ACCENT = "0B5CAD"
MUTED = "4A5F80"
FONT = '<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>'

Namen = Callable[[str], str]   # Schlüssel -> Bezeichnung, siehe begriffe.py

# Freitexte unter den Eckdaten: Feld -> Schlüssel der Überschrift
SECTIONS = {"beschreibung": "beschreibung_kurz", **{key: key for key in ("situation", "herausforderungen", "loesung", "sonstiges")}}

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
    + '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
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


def _facts(r: dict, namen: Namen) -> list[tuple[str, str]]:
    """Eckdaten oben im Steckbrief. Leere Angaben entfallen."""
    facts = {
        "zeitraum": fmt_zeitraum(r),
        "volumen": fmt_volumen(r),
        "klassifizierung": r.get("klassifizierung"),
        "abteilung": r.get("abteilung"),
        "kritis": r.get("kritis"),
        "themen": ", ".join(r.get("themen") or []),
    }
    return [(namen(key), value) for key, value in facts.items() if value]


def _page(r: dict, namen: Namen) -> str:
    """Absätze eines Steckbriefs."""
    body = []
    if r.get("refnr"):
        body.append(_p(_run(r["refnr"], size=18, color=MUTED), after=40))
    body.append(_p(_run(r["name"], bold=True, size=36), after=60))
    body.append(_p(_run(r["kunde"], size=24, color=MUTED), after=240))
    for label, value in _facts(r, namen):
        body.append(_p(_run(f"{label}: ", bold=True, size=20), _run(value, size=20), after=40))
    for key, label in SECTIONS.items():
        text = (r.get(key) or "").strip()
        if text:
            body.append(_p(_run(namen(label), bold=True, size=20, color=ACCENT, caps=True), before=240, after=60))
            body.append(_p(_run(text)))
    footer = f"{namen('klassifizierung_kurz')}: {r['klassifizierung']} · erstellt mit firefly-ARC"
    body.append(_p(_run(footer, size=16, color=MUTED), before=360))
    return "".join(body)


def steckbriefe_docx(refs: list[dict], namen: Namen) -> bytes:
    """Eine Word-Datei mit einem Steckbrief je Seite."""
    pages = [_page(r, namen) for r in refs]
    files = {
        "[Content_Types].xml": CONTENT_TYPES,
        "_rels/.rels": RELS,
        "word/document.xml": DOCUMENT_START + PAGE_BREAK.join(pages) + DOCUMENT_END,
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, content in files.items():
            z.writestr(name, content)
    return buf.getvalue()

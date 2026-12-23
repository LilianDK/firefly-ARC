"""Steckbrief einer Referenz als Word-Datei (.docx), ohne Zusatzpakete erzeugt."""
from __future__ import annotations

import io
import zipfile
from xml.sax.saxutils import escape

from .formatierung import fmt_volumen, fmt_zeitraum
from .labels import KEIN_KRITIS, STANDARD_KLASSIFIZIERUNG

ACCENT = "0B5CAD"
MUTED = "4A5F80"
FONT = '<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>'

CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>"""
RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""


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


def _body(r: dict, link_id: str) -> str:
    """Paragraphs of one Steckbrief."""
    klassifizierung = r.get("klassifizierung") or STANDARD_KLASSIFIZIERUNG
    body = []
    if r.get("refnr"):
        body.append(_p(_run(r["refnr"], size=18, color=MUTED), after=40))
    body.append(_p(_run(r["name"], bold=True, size=36), after=60))
    body.append(_p(_run(r["kunde"], size=24, color=MUTED), after=240))
    facts = [("Zeitraum", fmt_zeitraum(r)), ("Volumen", fmt_volumen(r)), ("Informationsklassifizierung", klassifizierung)]
    if r.get("abteilung"):
        facts.append(("Informationsquelle", r["abteilung"]))
    facts.append(("KRITIS-Sektor", r.get("kritis") or KEIN_KRITIS))
    if r.get("themen"):
        facts.append(("Themen", ", ".join(r["themen"])))
    for k, v in facts:
        body.append(_p(_run(k + ": ", bold=True, size=20), _run(v, size=20), after=40))
    if r.get("sharepoint"):
        body.append(_p(_run("SharePoint: ", bold=True, size=20), _link(r["sharepoint"], link_id), after=40))
    sections = [("Projektbeschreibung", r.get("beschreibung")), ("Ausgangssituation des Kunden", r.get("situation")),
                ("Herausforderungen", r.get("herausforderungen")), ("Lösung", r.get("loesung")), ("Sonstiges", r.get("sonstiges"))]
    for title, text in sections:
        if text and text.strip():
            body.append(_p(_run(title, bold=True, size=20, color=ACCENT, caps=True), before=240, after=60))
            body.append(_p(_run(text.strip())))
    body.append(_p(_run(f"Klassifizierung: {klassifizierung} · erstellt mit firefly-ARC", size=16, color=MUTED), before=360))
    return "".join(body)


PAGE_BREAK = '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'


def steckbriefe_docx(refs: list[dict]) -> bytes:
    """One Word file with one Steckbrief per page."""
    pages, links = [], []
    for i, r in enumerate(refs):
        link_id = f"rIdSP{i}"
        pages.append(_body(r, link_id))
        if r.get("sharepoint"):
            links.append(f'<Relationship Id="{link_id}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" '
                         f'Target="{escape(r["sharepoint"], {chr(34): "&quot;"})}" TargetMode="External"/>')
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
           'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><w:body>'
           + PAGE_BREAK.join(pages)
           + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr>'
           + "</w:body></w:document>")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CONTENT_TYPES)
        z.writestr("_rels/.rels", RELS)
        z.writestr("word/document.xml", doc)
        z.writestr("word/_rels/document.xml.rels", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + "".join(links) + "</Relationships>")
    return buf.getvalue()

"""Lebenslauf als PDF, gesetzt mit ReportLab und der mitgelieferten Schrift Open Sans."""

import io
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import HRFlowable, Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, TableStyle
from reportlab.platypus import Table as PdfTable

from . import models, photo

FONTS = Path(__file__).with_name("fonts")
for _name, _file in (("CV", "Regular"), ("CV-Bold", "Bold"), ("CV-Italic", "Italic")):
    pdfmetrics.registerFont(TTFont(_name, FONTS / f"OpenSans-{_file}.ttf"))
# Fett und kursiv zugleich kommt nicht vor, braucht aber einen Eintrag
pdfmetrics.registerFontFamily("CV", normal="CV", bold="CV-Bold", italic="CV-Italic", boldItalic="CV-Bold")

# Farben und Maße wie in tokens.css, Abschnitt 7 (1 px = 0,75 pt)
ACCENT, ACCENT_SOFT, RULE, LINE = (HexColor(c) for c in ("#0d55b8", "#e3effb", "#c9d6ec", "#d5dbe6"))
INK, INK_2, INK_3, INK_4, INK_5 = (HexColor(c) for c in ("#222222", "#333333", "#444444", "#555555", "#666666"))
MUTED = "#6b6b6b"
MARGIN = 14 * mm
WIDTH = A4[0] - 2 * MARGIN
DATE_COLUMN = 108   # Zeitraum samt Abstand zum Inhalt
LABEL_COLUMN = 62


def _style(name: str, size=9.75, color=INK, font="CV", **kw) -> ParagraphStyle:
    return ParagraphStyle(name, fontName=font, fontSize=size, leading=kw.pop("leading", size * 1.42), textColor=color,
                          splitLongWords=1, embeddedHyphenation=1, **kw)


TEXT = _style("text", spaceBefore=3)
BULLET = _style("bullet", leftIndent=13, bulletIndent=3, spaceBefore=1)
SMALL = _style("small", 7.9, INK_5, spaceBefore=4)
WHEN = _style("when", 9, INK_4)
TITLE = _style("title", 10.1, font="CV-Bold")
SUB = _style("sub", color=INK_2)
META = _style("meta", 9, INK_5)
LABEL = _style("label", 9, INK_4)
NAME = _style("name", 19.5, ACCENT, "CV-Bold")
JOB = _style("job", 11.25, INK_3, "CV-Bold", spaceBefore=1)
FACTS = _style("facts", 9, INK_3, spaceBefore=5)
HEADING = _style("heading", 9.75, ACCENT, "CV-Bold", spaceBefore=15)
CELL = _style("cell", 9, font="CV-Bold", alignment=1)
CELL_LEFT = _style("cell-left", 9, font="CV-Bold")
CELL_HEAD = _style("cell-head", 7.6, ACCENT, "CV-Bold", alignment=1)
CELL_NOTE = _style("cell-note", 9, INK_4, "CV-Italic")

NO_PADDING = [("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
              ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0), ("VALIGN", (0, 0), (-1, -1), "TOP")]


def _markup(runs: list[models.Run]) -> str:
    parts = []
    for run in runs:
        text = escape(run.text)
        if run.bold:
            text = f"<b>{text}</b>"
        if run.italic:
            text = f"<i>{text}</i>"
        if run.muted:
            text = f'<font color="{MUTED}">{text}</font>'
        if run.href:
            text = f'<a href={quoteattr(run.href)} color="#0d55b8">{text}</a>'
        parts.append(text)
    return "".join(parts)


def _columns(left: list, right: list, width: float, column: float) -> PdfTable:
    return PdfTable([[left, right]], colWidths=[column, width - column], style=NO_PADDING, splitInRow=1, hAlign="LEFT")


def _table(table: models.Table, width: float) -> PdfTable:
    grid = table.grid()
    count = len(grid[0])
    style = [("GRID", (0, 0), (-1, -1), .75, LINE), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
             ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
             ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
    if table.head:
        style.append(("BACKGROUND", (0, 0), (-1, table.head - 1), ACCENT_SOFT))
    rows = []
    for y, line in enumerate(grid):
        cells = []
        for x, cell in enumerate(line):
            if cell is None:
                cells.append("")
                continue
            if cell.colspan > 1 or cell.rowspan > 1:
                style.append(("SPAN", (x, y), (min(x + cell.colspan, count) - 1, min(y + cell.rowspan, len(grid)) - 1)))
            kind = CELL_HEAD if y < table.head else CELL_NOTE if cell.note else CELL_LEFT if cell.head else CELL
            cells.append(Paragraph(escape(cell.text), kind))
        rows.append(cells)
    first = width * .22 if count > 1 else width
    return PdfTable(rows, colWidths=[first] + [(width - first) / (count - 1)] * (count - 1) if count > 1 else [width],
                    style=TableStyle(style), repeatRows=table.head, spaceBefore=3)


def _block(block, width: float) -> list:
    match block:
        case models.Paragraph():
            return [Paragraph(_markup(block.runs), SMALL if block.small else TEXT)]
        case models.Bullets():
            return [Paragraph(_markup(item), BULLET, bulletText="•") for item in block.items]
        case models.Labeled():
            return [Spacer(0, 4)] + [
                _columns([Paragraph(escape(row.label), LABEL)], [f for part in row.content for f in _block(part, width - LABEL_COLUMN)],
                         width, LABEL_COLUMN)
                for row in block.rows
            ]
        case models.Table():
            return [_table(block, width)]
        case models.Entry():
            right = [Paragraph(_markup(runs), style) for runs, style in ((block.title, TITLE), (block.sub, SUB), (block.meta, META)) if runs]
            right += [f for part in block.body for f in _block(part, width - DATE_COLUMN)]
            return [_columns([Paragraph(escape(block.when), WHEN)], right, width, DATE_COLUMN), Spacer(0, 9)]


def _header(doc: models.Document) -> list:
    text = [Paragraph(escape(doc.name), NAME)]
    if doc.job:
        text.append(Paragraph(escape(doc.job), JOB))
    text += [Paragraph(_markup(fact), FACTS) for fact in doc.facts]
    picture = photo.jpeg(doc.photo)
    if picture:
        image = Image(io.BytesIO(picture), photo.WIDTH_MM * mm, photo.HEIGHT_MM * mm)
        text = [_columns([image], text, WIDTH, photo.WIDTH_MM * mm + 18)]
    return [*text, HRFlowable(width="100%", thickness=1.5, color=ACCENT, spaceBefore=12, spaceAfter=0)]


def _section(section: models.Section) -> list:
    heading = [Paragraph(escape(section.title.upper()), HEADING),
               HRFlowable(width="100%", thickness=.75, color=RULE, spaceBefore=3, spaceAfter=6)]
    first, *rest = [_block(block, WIDTH) for block in section.blocks] or [[]]
    # Die Überschrift bleibt beim ersten Eintrag, Einträge werden nur getrennt, wenn sie länger als eine Seite sind
    return [KeepTogether(heading + first), *(KeepTogether(flowables) for flowables in rest)]


def render(doc: models.Document) -> bytes:
    def page_number(canvas, template):
        if template.page > 1:
            canvas.setFont("CV", 7.5)
            canvas.setFillColor(INK_5)
            canvas.drawRightString(A4[0] - MARGIN, 8 * mm, str(template.page))

    buf = io.BytesIO()
    template = SimpleDocTemplate(
        buf, pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN, topMargin=MARGIN, bottomMargin=16 * mm,
        title=f"{doc.title} {doc.name}".strip(), author=doc.name, creator="firefly-ARC", lang=doc.lang,
    )
    for frame_side in ("leftMargin", "rightMargin"):   # der Rahmen von SimpleDocTemplate hat selbst 6 pt Innenabstand
        setattr(template, frame_side, MARGIN - 6)
    template._calc()
    template.build(_header(doc) + [f for section in doc.sections for f in _section(section)],
                   onFirstPage=page_number, onLaterPages=page_number)
    return buf.getvalue()

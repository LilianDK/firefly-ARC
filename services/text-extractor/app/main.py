"""Text-Extraktor: nimmt PDF- oder Word-Dateien (.docx) entgegen und liefert den reinen Text."""
import io

from docx import Document
from fastapi import FastAPI, HTTPException, UploadFile
from pypdf import PdfReader

MAX_BYTES = 15 * 1024 * 1024

app = FastAPI(title="firefly-ARC Text-Extraktor", version="1.0.0")


def _pdf_text(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    # Nur gegen Drucken/Kopieren geschützte PDFs lassen sich ohne Passwort öffnen
    if reader.is_encrypted and not reader.decrypt(""):
        raise HTTPException(422, "Das PDF ist passwortgeschützt. Bitte ohne Passwort speichern und erneut hochladen.")
    pages = [(page.extract_text() or "").strip() for page in reader.pages]
    return "\n\n".join(p for p in pages if p)


def _docx_text(data: bytes) -> str:
    doc = Document(io.BytesIO(data))
    lines: list[str] = [p.text for p in doc.paragraphs]
    # Viele Lebensläufe sind als Tabelle aufgebaut
    for table in doc.tables:
        for row in table.rows:
            cells: list[str] = []
            for cell in row.cells:
                text = cell.text.strip()
                if text and text not in cells:
                    cells.append(text)
            if cells:
                lines.append(" | ".join(cells))
    return "\n".join(line for line in lines if line.strip())


def _kind(file: UploadFile, data: bytes) -> str:
    name = (file.filename or "").lower()
    if data[:5] == b"%PDF-" or name.endswith(".pdf"):
        return "pdf"
    if data[:2] == b"PK" or name.endswith(".docx"):
        return "docx"
    if name.endswith(".doc") or data[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        raise HTTPException(415, "Alte Word-Dateien (.doc) werden nicht unterstützt. Bitte als .docx oder PDF speichern.")
    raise HTTPException(415, "Bitte eine PDF- oder Word-Datei (.docx) hochladen.")


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/extract")
async def extract(file: UploadFile):
    data = await file.read(MAX_BYTES + 1)
    if not data:
        raise HTTPException(400, "Die Datei ist leer.")
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "Die Datei ist zu groß (maximal 15 MB).")
    kind = _kind(file, data)
    try:
        text = _pdf_text(data) if kind == "pdf" else _docx_text(data)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(422, "Die Datei konnte nicht gelesen werden.")
    text = text.strip()
    if not text:
        raise HTTPException(422, "In der Datei wurde kein Text gefunden. Gescannte PDFs ohne Texterkennung werden nicht unterstützt.")
    return {"kind": kind, "characters": len(text), "text": text}

import io

import pytest
from docx import Document
from fastapi.testclient import TestClient
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas

from app.main import app

client = TestClient(app)


def make_pdf(text: str) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 750, text)
    c.save()
    return buf.getvalue()


def make_docx() -> bytes:
    doc = Document()
    doc.add_paragraph("Anna Beispiel")
    table = doc.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "2018 - 2021"
    table.rows[0].cells[1].text = "Data Scientist, Muster AG"
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_pdf():
    r = client.post("/extract", files={"file": ("cv.pdf", make_pdf("Anna Beispiel, Data Scientist"), "application/pdf")})
    assert r.status_code == 200
    assert r.json()["kind"] == "pdf"
    assert "Anna Beispiel" in r.json()["text"]


def test_docx_with_table():
    r = client.post("/extract", files={"file": ("cv.docx", make_docx(), "application/octet-stream")})
    assert r.status_code == 200
    text = r.json()["text"]
    assert "Anna Beispiel" in text and "2018 - 2021 | Data Scientist, Muster AG" in text


def test_rejects_other_files():
    r = client.post("/extract", files={"file": ("a.txt", b"hello", "text/plain")})
    assert r.status_code == 415
    r = client.post("/extract", files={"file": ("a.doc", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1xx", "application/msword")})
    assert r.status_code == 415 and ".docx" in r.json()["detail"]


def test_empty_and_textless():
    assert client.post("/extract", files={"file": ("a.pdf", b"", "application/pdf")}).status_code == 400
    r = client.post("/extract", files={"file": ("a.pdf", make_pdf(""), "application/pdf")})
    assert r.status_code == 422


def encrypted_pdf(user_password: str, algorithm: str) -> bytes:
    writer = PdfWriter()
    writer.append(PdfReader(io.BytesIO(make_pdf("Anna Beispiel"))))
    writer.encrypt(user_password, "besitzer", algorithm=algorithm)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


@pytest.mark.parametrize("algorithm", ["RC4-128", "AES-128", "AES-256"])
def test_encrypted_pdf(algorithm):
    # nur Drucken/Kopieren eingeschränkt: lesbar
    r = client.post("/extract", files={"file": ("cv.pdf", encrypted_pdf("", algorithm), "application/pdf")})
    assert r.status_code == 200, r.text
    assert "Anna Beispiel" in r.json()["text"]
    # Passwort zum Öffnen nötig: klare Meldung
    r = client.post("/extract", files={"file": ("cv.pdf", encrypted_pdf("geheim", algorithm), "application/pdf")})
    assert r.status_code == 422 and "passwortgeschützt" in r.json()["detail"]

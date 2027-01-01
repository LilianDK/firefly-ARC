"""Lebenslauf als ODT, PDF und YAML. Braucht keine MongoDB."""

import base64
import io
import xml.etree.ElementTree as ET
import zipfile

import pytest
import yaml
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader

from app.lebenslauf import photo
from app.lebenslauf.models import Document, Table
from app.main import app

TEXT = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
TABLE = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"


def picture(kind="PNG") -> str:
    out = io.BytesIO()
    Image.new("RGB", (300, 200), "red").save(out, kind)
    return f"data:image/{kind.lower()};base64,{base64.b64encode(out.getvalue()).decode()}"


def run(text, **style):
    return {"text": text, **style}


def document(**changes) -> dict:
    return {
        "lang": "de", "title": "Lebenslauf", "name": "Dr. Łucja Müller", "job": "Ärztin & <Beraterin>",
        "facts": [[run("Staatsangehörigkeit:", bold=True), run(" polnisch")]],
        "photo": picture(),
        "sections": [
            {"title": "Projekte", "blocks": [{
                "kind": "entry", "when": "Jan. 2024 – heute", "title": [run("Plattform")],
                "sub": [run("Kunde · "), run("example.org", href="https://example.org/?a=1&b=2")],
                "body": [
                    {"kind": "paragraph", "runs": [run("Zeile mit \x0b Steuerzeichen")]},
                    {"kind": "labeled", "rows": [
                        {"label": "Situation", "content": [{"kind": "paragraph", "runs": [run("Altbestand")]}]},
                        {"label": "Vorgehen", "content": [{"kind": "list", "items": [[run("Analyse")], [run("Umbau")]]}]},
                    ]},
                ],
            }]},
            {"title": "Sprachkenntnisse", "blocks": [{"kind": "table", "head": 2, "rows": [
                [{"head": True, "rowspan": 2}, {"text": "Verstehen", "colspan": 2, "head": True}],
                [{"text": "Hören", "head": True}, {"text": "Lesen", "head": True}],
                [{"text": "Englisch", "head": True}, {"text": "C1"}, {"text": "B2"}],
                [{"note": True}, {"text": "TOEFL", "colspan": 2, "note": True}],
            ]}]},
        ],
        **changes,
    }


@pytest.fixture()
def client():
    return TestClient(app)   # ohne „with“: kein Start der Anwendung, keine Datenbank


def odt(client, doc):
    response = client.post("/api/lebenslauf.odt", json=doc)
    assert response.status_code == 200, response.text
    return response, zipfile.ZipFile(io.BytesIO(response.content))


def pdf(client, doc):
    response = client.post("/api/lebenslauf.pdf", json=doc)
    assert response.status_code == 200, response.text
    return response, PdfReader(io.BytesIO(response.content))


def test_odt_ist_gueltig_aufgebaut_und_vollstaendig(client):
    response, archive = odt(client, document())
    assert response.headers["content-type"] == "application/vnd.oasis.opendocument.text"
    assert "filename*=UTF-8''Lebenslauf-Dr-%C5%81ucja-M%C3%BCller.odt" in response.headers["content-disposition"]
    first = archive.infolist()[0]
    assert (first.filename, first.compress_type) == ("mimetype", zipfile.ZIP_STORED)
    for name in archive.namelist():
        if name.endswith(".xml"):
            ET.fromstring(archive.read(name))
    content = ET.fromstring(archive.read("content.xml"))
    text = "".join(content.itertext())
    for part in ("Dr. Łucja Müller", "Ärztin & <Beraterin>", "polnisch", "Jan. 2024 – heute", "Plattform", "Altbestand", "Umbau", "TOEFL"):
        assert part in text
    assert [h.text for h in content.iter(f"{TEXT}h")] == ["Projekte", "Sprachkenntnisse"]
    assert content.find(f".//{TEXT}a").get("{http://www.w3.org/1999/xlink}href") == "https://example.org/?a=1&b=2"
    assert Image.open(io.BytesIO(archive.read("Pictures/foto.jpg"))).size == photo.SIZE


def test_odt_verwendet_nur_vorhandene_vorlagen(client):
    _, archive = odt(client, document())
    style = "{urn:oasis:names:tc:opendocument:xmlns:style:1.0}name"
    roots = [ET.fromstring(archive.read(name)) for name in ("content.xml", "styles.xml")]
    known = {node.get(style) for root in roots for node in root.iter() if node.get(style)}
    used = {value for node in roots[0].iter() for key, value in node.attrib.items() if key.endswith("}style-name")}
    assert used and not used - known


def test_pdf_enthaelt_alle_angaben(client):
    response, reader = pdf(client, document())
    assert response.headers["content-type"] == "application/pdf"
    assert "Lebenslauf-Dr-%C5%81ucja-M%C3%BCller.pdf" in response.headers["content-disposition"]
    text = reader.pages[0].extract_text()
    for part in ("Dr. Łucja Müller", "Ärztin & <Beraterin>", "PROJEKTE", "Jan. 2024 – heute", "Altbestand", "Umbau", "TOEFL"):
        assert part in text
    assert len(reader.pages[0].images) == 1
    assert reader.metadata.title == "Lebenslauf Dr. Łucja Müller"


def test_pdf_bricht_sehr_lange_eintraege_um(client):
    long = {"kind": "paragraph", "runs": [run("Wort " * 3000 + "x" * 500 + " Ende")]}
    entry = {"kind": "entry", "title": [run("Lang")], "body": [long, {"kind": "labeled", "rows": [{"label": "Vorgehen", "content": [long]}]}]}
    _, reader = pdf(client, document(sections=[{"title": "Projekte", "blocks": [entry]}]))
    assert len(reader.pages) > 3
    assert sum(page.extract_text().count("Ende") for page in reader.pages) == 2


def test_unlesbares_foto_und_leerer_lebenslauf(client):
    for value in ("", "data:image/png;base64,AAAA", "https://example.org/foto.png", "data:image/svg+xml;base64,PHN2Zy8+"):
        doc = document(photo=value, name="", job="", facts=[], sections=[])
        assert "Pictures/foto.jpg" not in odt(client, doc)[1].namelist()
        response, reader = pdf(client, doc)
        assert len(reader.pages) == 1
        assert "Lebenslauf.pdf" in response.headers["content-disposition"]


def test_nur_sichere_links():
    doc = Document(**document(facts=[[run("x", href="javascript:alert(1)")], [run("y", href="mailto:a@example.org")]]))
    assert [fact[0].href for fact in doc.facts] == ["", "mailto:a@example.org"]


def test_raster_fuellt_verbundene_zellen():
    grid = Table(**document()["sections"][1]["blocks"][0]).grid()
    assert [[cell and cell.text for cell in line] for line in grid] == [
        ["", "Verstehen", None], [None, "Hören", "Lesen"], ["Englisch", "C1", "B2"], ["", "TOEFL", None]]


def test_yaml_enthaelt_die_angaben_unveraendert(client):
    daten = {"language": "de", "personal": {"lastName": "Müller", "nationality": ["no"]},
             "work": [{"position": "Ärztin: Chefin", "from": "2024-01", "current": True, "description": "Eins\nZwei \x0b\n- Drei"}]}
    response = client.post("/api/lebenslauf.yaml", json={"title": "Lebenslauf", "name": "Łucja Müller", "lebenslauf": daten})
    assert response.status_code == 200, response.text
    assert "Lebenslauf-%C5%81ucja-M%C3%BCller.yaml" in response.headers["content-disposition"]
    assert "lastName: Müller" in response.text
    assert yaml.safe_load(response.content) == daten

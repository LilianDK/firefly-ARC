"""hornet: Projektreferenzen pflegen, herunterladen, aus Dokumenten vorbefüllen und übernehmen."""

import csv
import io
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import httpx
import pytest
import yaml

from app import config, uploads
from app.hornet import begriffe, document, labels, takeover


def test_anlegen_aendern_loeschen(references):
    client, add = references
    ref = add()
    assert ref["refnr"] == "hornet-arc-0001"
    path = f"/api/referenzen/{ref['id']}"
    assert client.get(path).json() == ref
    changed = client.put(path, json={**ref, "laufend": True}).json()
    assert (changed["bis"], changed["refnr"], changed["createdAt"]) == ("", ref["refnr"], ref["createdAt"])
    assert client.delete(path).status_code == 204
    assert client.get(path).status_code == client.put(path, json=ref).status_code == client.delete(path).status_code == 404
    assert add()["refnr"] == "hornet-arc-0002"   # Nummern werden nicht wiederverwendet


@pytest.mark.parametrize("values", [
    {"von": "2024-13"}, {"bis": "2020"}, {"bis": ""}, {"volumenPT": None, "volumenEUR": None},
    {"kritis": "Unbekannt"}, {"name": " "}, {"beschreibung": "x" * 1501},
])
def test_ungueltige_eingaben(references, reference, values):
    client, _ = references
    assert client.post("/api/referenzen", json={**reference, **values}).status_code == 422


def test_filter_nach_einheit(references):
    client, add = references
    add(name="A", volumenEUR=None)
    add(name="B", volumenPT=None)
    assert [r["name"] for r in client.get("/api/referenzen?einheit=EUR").json()] == ["B"]


def test_export_und_import(references):
    client, add = references
    add(volumenPT=1234.5, themen=["Trustworthy AI", "Souveräne Cloud"])
    rows = list(csv.reader(io.StringIO(client.get("/api/export.csv").content.decode("utf-8-sig")), delimiter=";"))
    row = dict(zip(*rows))
    assert (row["Volumen PT"], row["Themen"]) == ("1234,5", "Trustworthy AI; Souveräne Cloud")
    export = client.get("/api/export.json").json()
    result = client.post("/api/import", json=[*export, {"name": "unvollständig"}]).json()
    assert (result["importiert"], [e["index"] for e in result["fehler"]]) == (1, [1])
    first, second = client.get("/api/referenzen").json()
    assert first["createdAt"] == second["createdAt"] and first["refnr"] != second["refnr"]


def test_export_ods(references):
    client, add = references
    add(name="=1+1", volumenPT=1234.5, volumenEUR=None, themen=["Trustworthy AI", "Souveräne Cloud"], situation="Zeile 1 & <b>\n  Zeile\x0b 2")
    response = client.get("/api/export.ods")
    assert re.search(r"filename\*=UTF-8''projektreferenzen-[\d-]+\.ods", response.headers["content-disposition"])
    archive = zipfile.ZipFile(io.BytesIO(response.content))
    assert (archive.infolist()[0].filename, archive.infolist()[0].compress_type) == ("mimetype", zipfile.ZIP_STORED)
    for name in archive.namelist()[1:]:
        ET.fromstring(archive.read(name))
    ns = "{urn:oasis:names:tc:opendocument:xmlns:%s:1.0}"
    rows = [row.findall(f"{ns % 'table'}table-cell") for row in ET.fromstring(archive.read("content.xml")).iter(f"{ns % 'table'}table-row")]
    assert len(rows) == 2
    row = dict(zip(["".join(cell.itertext()) for cell in rows[0]], rows[1], strict=True))
    value = f"{ns % 'office'}value"
    assert (row["Volumen PT"].get(value), row["Volumen EUR"].get(value)) == ("1234.5", None)
    assert row["Projektname"].get(f"{ns % 'office'}value-type") == "string" and "".join(row["Projektname"].itertext()) == "=1+1"
    assert "".join(row["Themen"].itertext()) == "Trustworthy AI; Souveräne Cloud"
    assert [p.text for p in row["Ausgangssituation"]] == ["Zeile 1 & <b>", None]   # zwei Absätze, der zweite beginnt mit <text:s>


def test_export_yaml(references):
    client, add = references
    ref = add(von="2024", situation="Zeile 1\nZeile 2: ü", abteilung="no", themen=["Trustworthy AI"])
    response = client.get("/api/export.yaml")
    assert "Zeile 2: ü" in response.text
    exported, = yaml.safe_load(response.text)
    assert exported == {k: v for k, v in ref.items() if k not in ("id", "uebersetzung")}
    assert client.post("/api/import", json=[exported]).json()["importiert"] == 1


def test_word_steckbriefe(references):
    client, add = references
    a, b = add(name="Projekt A", volumenPT=1234.5, von="2024", bis="2024-05"), add(name="Projekt B")

    def text(response):
        assert response.status_code == 200
        return zipfile.ZipFile(io.BytesIO(response.content)).read("word/document.xml").decode()

    single = client.get(f"/api/referenzen/{a['id']}/steckbrief.docx")
    assert "hornet-arc-0001-Projekt-A.docx" in single.headers["Content-Disposition"]
    assert "1.234,5 PT" in text(single) and "2024 – 05/2024" in text(single)
    both = text(client.post("/api/steckbriefe.docx", json={"ids": [b["id"], a["id"], b["id"], "fehlt"]}))
    assert both.count('w:type="page"') == 1 and both.index("Projekt A") < both.index("Projekt B")
    assert client.post("/api/steckbriefe.docx", json={"ids": ["fehlt"]}).status_code == 404


def test_abteilung_umbenennen(references):
    client, add = references
    add()
    path = "/api/pflege/abteilung-umbenennen"
    assert client.post(path, json={"alt": "ISEC", "neu": " SEC "}).json() == {"geaendert": 1}
    assert client.get("/api/pflege/abteilungen").json() == [{"kuerzel": "SEC", "anzahl": 1}]
    assert client.post(path, json={"alt": "SEC", "neu": " "}).status_code == 422


def test_abteilung_anlegen_und_loeschen(references):
    client, add = references
    add()
    path, rename = "/api/pflege/abteilungen", "/api/pflege/abteilung-umbenennen"
    assert client.post(path, json={"kuerzel": " CT/A "}).json() == [{"kuerzel": "CT/A", "anzahl": 0}, {"kuerzel": "ISEC", "anzahl": 1}]
    for known in ("ct/a", "isec"):
        assert client.post(path, json={"kuerzel": known}).status_code == 409
    for invalid in (" ", "x" * 41):
        assert client.post(path, json={"kuerzel": invalid}).status_code == 422
    # Umbenennen wirkt auch ohne Referenz, auf denselben Namen ändert es nichts
    for neu in ("CT & B", "CT & B"):
        assert client.post(rename, json={"alt": client.get(path).json()[0]["kuerzel"], "neu": neu}).json() == {"geaendert": 0}
        assert client.get(path).json()[0] == {"kuerzel": "CT & B", "anzahl": 0}
    # Ein angelegtes Kürzel bleibt, wenn die letzte Referenz damit gelöscht wird
    ref = add(abteilung="CT & B")
    assert client.delete(path, params={"kuerzel": "CT & B"}).status_code == 409
    client.delete(f"/api/referenzen/{ref['id']}")
    assert client.get(path).json()[0] == {"kuerzel": "CT & B", "anzahl": 0}
    assert client.delete(path, params={"kuerzel": "CT & B"}).json() == [{"kuerzel": "ISEC", "anzahl": 1}]


# ---------------------------------------------------------------- Dokument auslesen


def test_dokument_auslesen(llm, monkeypatch):
    async def extract(*_args):
        return "Projekt Portal für die Stadt"

    monkeypatch.setattr(uploads, "extract_text", extract)
    answer = {"name": " Portal ", "von": "2024-03", "bis": "irgendwann", "laufend": True, "volumenPT": "viel", "volumenEUR": 5000,
              "kritis": "Unbekannt", "themen": ["Trustworthy AI", "Quatsch"], "fremd": 1}
    llm["answer"] = lambda _request: httpx.Response(200, json={"message": {"content": json.dumps(answer)}})
    response = llm["client"].post("/api/dokument-auslesen", files={"file": ("a.pdf", b"x")})
    assert response.json() == {"felder": {
        "name": "Portal", "von": "2024-03", "laufend": True, "volumenEUR": 5000, "themen": ["Trustworthy AI"]}}
    payload = json.loads(llm["calls"][-1].content)
    assert payload["format"] == document.schema(begriffe.Begriffe({})) and "Stadt" in payload["messages"][1]["content"]
    assert "Schreibe auf Deutsch" in payload["messages"][0]["content"]
    llm["client"].post("/api/dokument-auslesen", files={"file": ("a.pdf", b"x")}, headers={"X-Language": "en"})
    assert "Schreibe auf Englisch" in json.loads(llm["calls"][-1].content)["messages"][0]["content"]
    assert llm["client"].post("/api/dokument-auslesen", files={"file": ("a.pdf", b"")}).status_code == 400
    llm["answer"] = lambda _request: httpx.Response(500)
    assert llm["client"].post("/api/dokument-auslesen", files={"file": ("a.pdf", b"x")}).status_code == 503


# ---------------------------------------------------------------- Übernahme aus der früheren Anwendung


@pytest.fixture()
def old_hornet(references, reference, monkeypatch):
    """Bisheriges hornet mit zwei Referenzen; response lässt sich je Test ersetzen."""
    old = [{**reference, "id": f"alt{i}", "refnr": f"hornet-arc-{i:04d}", "name": f"Alt {i}",
            "createdAt": "2026-01-02T09:00:00+00:00", "updatedAt": "2026-03-04T10:00:00+00:00"} for i in (1, 7)]
    state = {"response": httpx.Response(200, json=old), "old": old}
    real = httpx.AsyncClient

    def handler(request):
        assert (request.method, request.url.path) == ("GET", "/api/referenzen")   # dort wird nur gelesen
        if isinstance(state["response"], Exception):
            raise state["response"]
        return state["response"]

    monkeypatch.setattr(takeover.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(config, "HORNET_URL", "http://hornet")
    state["client"], state["add"] = references
    state["run"] = lambda: state["client"].portal.call(takeover.take_over)
    return state


def test_uebernahme(old_hornet):
    client, add = old_hornet["client"], old_hornet["add"]
    own = add(name="Schon neu angelegt")
    assert own["refnr"] == "hornet-arc-0001"
    assert client.get("/api/uebernahme").json() == {"offen": True}
    # Noch nicht übernommen darf nicht wie „gelöscht“ aussehen
    lookup = {"ids": ["alt1", "weg"]}
    assert client.post("/api/hornet/projects/lookup", json=lookup).json() == {"projects": [], "missing": []}

    assert old_hornet["run"]() == 2
    assert client.get("/api/uebernahme").json() == {"offen": False}
    ref = client.get("/api/referenzen/alt7").json()
    assert ref == {**ref, **old_hornet["old"][1]}   # Kennung, Nummer, Zeiten und Inhalt unverändert
    assert client.get(f"/api/referenzen/{own['id']}").json()["refnr"] == "hornet-arc-0008"
    assert add()["refnr"] == "hornet-arc-0009"
    body = client.post("/api/hornet/projects/lookup", json=lookup).json()
    assert [p["id"] for p in body["projects"]] == ["alt1"] and body["missing"] == ["weg"]


def test_uebernahme_ueberschreibt_nichts(old_hornet):
    client = old_hornet["client"]
    old_hornet["run"]()
    ref = client.get("/api/referenzen/alt1").json()
    client.put("/api/referenzen/alt1", json={**ref, "name": "Hier geändert"})
    assert old_hornet["run"]() == 0
    assert client.get("/api/referenzen/alt1").json()["name"] == "Hier geändert"


@pytest.mark.parametrize("response", [
    httpx.ConnectError("aus"), httpx.Response(500), httpx.Response(200, text="<html>"), httpx.Response(200, json={"a": 1}),
    httpx.Response(200, json=[{"id": "x", "name": "unvollständig"}]),
])
def test_uebernahme_wird_wiederholt(old_hornet, monkeypatch, response):
    good, old_hornet["response"] = old_hornet["response"], response
    client, waits = old_hornet["client"], []

    async def sleep(seconds):
        waits.append(seconds)
        assert client is not None and len(waits) < 3
        if len(waits) == 2:
            old_hornet["response"] = good

    class FakeAsyncio:
        pass

    FakeAsyncio.sleep = staticmethod(sleep)
    monkeypatch.setattr(takeover, "asyncio", FakeAsyncio)
    client.portal.call(takeover.run)
    assert waits == [takeover.RETRY_SECONDS] * 2
    assert len(client.get("/api/referenzen").json()) == 2


# ---------------------------------------------------------------- Feldlängen


def test_feldlaengen_der_oberflaeche():
    """labels.py und die Eingabefelder müssen dieselben Grenzen haben."""
    html = (Path(__file__).parents[3] / "frontend" / "public" / "index.html").read_text(encoding="utf-8")
    for field, length in labels.MAX_LAENGE.items():
        assert re.search(rf'id="f_{field}"[^>]*maxlength="{length}"', html), field

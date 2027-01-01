"""Bezeichnungen und Auswahllisten, die Admins pflegen: Rechte, Umbenennen in allen Referenzen, Word/CSV und Vertraulichkeit."""

import csv
import io
import json
import re
import zipfile
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

from app import demo
from app.auth import User, find_user
from app.db import database
from app.hornet import begriffe, labels
from app.main import app

from .test_auth import as_user, portal  # noqa: F401

PATH = "/api/admin/begriffe"


@pytest.fixture()
def admin(references):
    """API als Admin: put(name, ändern) lädt den Stand, ändert die Einträge und speichert sie."""
    client, add = references
    app.dependency_overrides[find_user] = lambda: User("chefin", True)

    def put(name, change, revision=None):
        data = client.get(PATH).json()
        part = data["bezeichnungen"] if name == "bezeichnungen" else data["listen"][name]
        entries = part["eintraege"]
        entries = change(entries) or entries
        return client.put(f"{PATH}/{name}", json={"revision": part["revision"] if revision is None else revision, "eintraege": entries})

    yield client, add, put
    app.dependency_overrides.clear()


def rename(old, new):
    def change(entries):
        next(e for e in entries if e["de"] == old).update(de=new, en="")
    return change


def add_entry(**values):
    return lambda entries: [*entries, {"id": None, "en": "", "aktiv": True, **values}]


def without(name):
    return lambda entries: [e for e in entries if e["de"] != name]


def hide(name):
    return lambda entries: next(e for e in entries if e["de"] == name).update(aktiv=False)


def test_nur_admins_duerfen_aendern(references, portal):  # noqa: F811
    client, _ = references
    assert client.get("/api/begriffe").status_code == 401
    assert client.get("/api/begriffe", headers=as_user("ben")).status_code == 200
    body = {"revision": 0, "eintraege": {"abteilung": {"de": "Quelle", "en": "Source"}}}
    for headers, status in (({}, 401), (as_user("ben"), 403), (as_user("chefin"), 200)):
        assert client.get(PATH, headers=headers).status_code == status
        assert client.put(f"{PATH}/bezeichnungen", json=body, headers=headers).status_code == status
    assert client.get("/api/begriffe", headers=as_user("ben")).json()["bezeichnungen"]["abteilung"] == {"de": "Quelle", "en": "Source"}
    assert client.get(PATH, headers=as_user("chefin")).json()["bezeichnungen"]["updatedBy"] == "chefin"


def test_ohne_aenderung_gilt_das_ausgelieferte(admin):
    client, *_ = admin
    data = client.get("/api/begriffe").json()
    assert data["bezeichnungen"]["abteilung"] == {"de": "Informationsquelle", "en": "Information source"}
    assert [e["de"] for e in data["listen"]["klassifizierung"]] == ["Öffentlich", "Intern", "Vertraulich", "Streng vertraulich"]
    assert client.portal.call(database.reference_settings.count_documents, {}) == 0


def test_bezeichnungen_in_word_und_csv(admin):
    client, add, put = admin
    ref = add(themen=["Trustworthy AI"])
    new = {"abteilung": {"de": " Quelle <A&B> ", "en": ""}, "volumen": {"de": "Umfang", "en": ""}, "klassifizierung_kurz": {"de": "Stufe", "en": "Level"}}
    assert put("bezeichnungen", lambda entries: entries.update(new)).status_code == 200
    names = client.get("/api/begriffe").json()["bezeichnungen"]
    assert names["abteilung"] == {"de": "Quelle <A&B>", "en": "Quelle <A&B>"}   # ohne Englisch gilt Deutsch
    heads = next(csv.reader(io.StringIO(client.get("/api/export.csv").content.decode("utf-8-sig")), delimiter=";"))
    assert heads == ["ID", "Projektname", "Auftraggeber", "Von", "Bis", "Laufend", "Umfang PT", "Umfang EUR", "Stufe", "Quelle <A&B>", "KRITIS-Sektor",
                     "Themen", "Projektbeschreibung", "Ausgangssituation", "Herausforderungen", "Lösung", "Sonstiges"]
    word = zipfile.ZipFile(io.BytesIO(client.get(f"/api/referenzen/{ref['id']}/steckbrief.docx").content)).read("word/document.xml").decode()
    assert "Quelle &lt;A&amp;B&gt;: " in word and "Stufe: Intern · erstellt" in word
    # Leer stellt das Ausgelieferte wieder her, gespeichert werden nur Abweichungen
    put("bezeichnungen", lambda entries: entries.update(dict.fromkeys(new, {"de": "", "en": ""})))
    assert client.portal.call(database.reference_settings.find_one, {"_id": "bezeichnungen"})["eintraege"] == {}


def test_umbenennen_stellt_alle_referenzen_um(admin, reference):
    client, add, put = admin
    ref = add(kritis="Energie", themen=["Trustworthy AI", "Souveräne Cloud"], klassifizierung="Vertraulich")
    other = add(name="B")
    for liste, old, new in (("kritis", "Energie", "Strom"), ("themen", "Trustworthy AI", "KI"), ("klassifizierung", "Vertraulich", "Geheim")):
        assert put(liste, rename(old, new)).status_code == 200
    now = client.get(f"/api/referenzen/{ref['id']}").json()
    assert (now["kritis"], now["themen"], now["klassifizierung"]) == ("Strom", ["KI", "Souveräne Cloud"], "Geheim")
    assert now["updatedAt"] == ref["updatedAt"]
    assert client.get(f"/api/referenzen/{other['id']}").json() == other
    # Ein Formular oder Export von vorher nennt noch den früheren Namen
    saved = client.put(f"/api/referenzen/{ref['id']}", json=ref).json()
    assert (saved["kritis"], saved["themen"], saved["klassifizierung"]) == ("Strom", ["KI", "Souveräne Cloud"], "Geheim")
    client.post("/api/import", json=[{**reference, "kritis": "Energie"}, {**reference, "kritis": "Quatsch"}]).json()
    assert sorted(r["kritis"] for r in client.get("/api/referenzen").json()) == ["Kein KRITIS", "Strom", "Strom"]
    answer = client.post("/api/referenzen", json={**reference, "kritis": "Quatsch"})
    assert (answer.status_code, answer.json()["detail"]) == (422, "KRITIS-Sektor „Quatsch“ steht nicht in der Auswahlliste.")
    client.portal.call(demo.load)
    assert client.portal.call(database.references.count_documents, {"klassifizierung": "Vertraulich"}) == 0
    # Zurück zum alten Namen
    assert put("kritis", rename("Strom", "Energie")).status_code == 200
    assert client.get(f"/api/referenzen/{ref['id']}").json()["kritis"] == "Energie"


def test_standardwert_folgt_der_umbenennung(admin, reference):
    client, _, put = admin
    put("klassifizierung", rename("Intern", "Nur intern"))
    del reference["klassifizierung"], reference["kritis"]
    ref = client.post("/api/referenzen", json=reference).json()
    assert (ref["klassifizierung"], ref["kritis"]) == ("Nur intern", "Kein KRITIS")


def test_vertraulichkeit_haengt_nicht_am_namen(admin):
    client, add, put = admin
    put("klassifizierung", rename("Vertraulich", "Geheim"))
    put("klassifizierung", rename("Intern", "Hausintern"))
    put("klassifizierung", add_entry(de="Frei für alle"))
    for level, confidential in (("Öffentlich", False), ("Hausintern", False), ("Geheim", True), ("Streng vertraulich", True), ("Frei für alle", True)):
        ref = add(klassifizierung=level)
        found = client.post("/api/hornet/projects/lookup", json={"ids": [ref["id"]]}).json()["projects"][0]
        assert (found["classification"], found["confidential"]) == (level, confidential)
    # Was in keiner Liste steht, gilt als vertraulich
    client.portal.call(database.references.update_one, {"_id": ref["id"]}, {"$set": {"klassifizierung": "Unbekannt"}})
    assert client.post("/api/hornet/projects/lookup", json={"ids": [ref["id"]]}).json()["projects"][0]["confidential"] is True
    # Der frühere Name einer vertraulichen Stufe lässt sich nicht an eine offene vergeben, auch nicht im Tausch
    assert put("klassifizierung", rename("Hausintern", "vertraulich")).status_code == 422

    def swap(entries):
        entries[1]["de"], entries[2]["de"] = entries[2]["de"], entries[1]["de"]
    assert put("klassifizierung", swap).status_code == 422


def test_ausblenden_und_loeschen(admin):
    client, add, put = admin
    assert put("themen", add_entry(de="Drohnen", en="Drones")).status_code == 200
    ref = add(themen=["Drohnen"])
    assert "steht noch in Referenzen" in put("themen", without("Drohnen")).json()["detail"]
    assert put("themen", hide("Drohnen")).status_code == 200
    # Ausgeblendet: nicht mehr zur Wahl, aber in vorhandenen Referenzen weiter gültig
    assert "Drohnen" not in client.portal.call(begriffe.laden).auswahl("themen")
    assert client.put(f"/api/referenzen/{ref['id']}", json=ref).json()["themen"] == ["Drohnen"]
    client.delete(f"/api/referenzen/{ref['id']}")
    assert put("themen", without("Drohnen")).status_code == 200
    assert "gehört zur Anwendung" in put("themen", without("Trustworthy AI")).json()["detail"]
    assert "lässt sich nicht ausblenden" in put("kritis", hide("Kein KRITIS")).json()["detail"]


@pytest.mark.parametrize("entry", [
    {"de": " "}, {"de": "a;b"}, {"de": "{a}"}, {"de": "a\nb"}, {"de": "x" * 81}, {"de": "ENERGIE"}, {"de": "Neu", "en": "Energy"}, {"de": "Neu", "id": "fremd"},
])
def test_ungueltige_eintraege(admin, entry):
    client, _, put = admin
    assert put("kritis", add_entry(**entry)).status_code == 422
    assert client.portal.call(database.reference_settings.count_documents, {}) == 0


def test_zwei_admins_ueberschreiben_sich_nicht(admin):
    _, _, put = admin
    for name, change in (("themen", hide("Trustworthy AI")), ("bezeichnungen", lambda entries: None)):
        assert put(name, change).status_code == 200
        assert put(name, change, revision=0).status_code == 409
        assert put(name, change).status_code == 200


def test_abgebrochenes_umbenennen_wird_nachgeholt(admin):
    client, add, put = admin
    put("kritis", rename("Energie", "Strom"))
    ref = add(kritis="Strom", themen=[])
    client.portal.call(database.references.update_one, {"_id": ref["id"]}, {"$set": {"kritis": "Energie"}})
    client.portal.call(begriffe.abgleichen)
    assert client.get(f"/api/referenzen/{ref['id']}").json()["kritis"] == "Strom"


def test_entfallener_sharepoint_link_erscheint_nirgends(admin, reference):
    client, add, _ = admin
    ref = add(sharepoint="https://neu.example")
    client.portal.call(database.references.update_one, {"_id": ref["id"]}, {"$set": {"sharepoint": "https://alt.example"}})
    client.put(f"/api/referenzen/{ref['id']}", json=reference)
    for path in ("/api/referenzen", "/api/export.json", "/api/export.csv", "/api/export.yaml"):
        assert "alt.example" not in client.get(path).text and "sharepoint" not in client.get(path).text.lower()
    # Gelöscht ist der gespeicherte Link damit nicht
    assert client.portal.call(database.references.find_one, {"_id": ref["id"]})["sharepoint"] == "https://alt.example"


def test_datenmodell_passt_zu_den_dokumenten(admin):
    client, add, put = admin
    add(themen=["Trustworthy AI"])
    put("themen", rename("Trustworthy AI", "KI"))
    put("bezeichnungen", lambda entries: entries["abteilung"].update(de="Quelle"))
    client.post("/api/pflege/abteilungen", json={"kuerzel": "CT"})
    model = yaml.safe_load((Path(__file__).parents[3] / "frontend/public/datenmodell.yaml").read_text(encoding="utf-8"))

    async def docs(collection):
        return [doc async for doc in collection.find({})]
    for name, collection in (("Projektreferenz", database.references), (None, database.reference_settings)):
        for doc in client.portal.call(docs, collection):
            kind = name or {"bezeichnungen": "Feldbezeichnungen", "abteilungen": "Abteilungskuerzel"}.get(doc["_id"], "Auswahlliste")
            Draft202012Validator({**{k: model[k] for k in ("$schema", "$defs")}, "$ref": f"#/$defs/{kind}"}).validate(doc)
    fields = model["$defs"]["Projektreferenz"]["properties"]
    assert fields["abteilung"]["title"] == labels.BEZEICHNUNGEN["abteilung"][0]


def test_schluessel_der_oberflaeche():
    """Jede Bezeichnung, die die Oberfläche verwendet, gibt es in labels.py, und jede aus labels.py wird verwendet."""
    public = Path(__file__).parents[3] / "frontend" / "public"
    page = (public / "index.html").read_text(encoding="utf-8")
    keys = set(re.findall(r'data-b="(\w+)"', page))
    for file in (public / "hornet").glob("*.js"):
        text = file.read_text(encoding="utf-8")
        keys |= set(re.findall(r"\b(?:name|label|missing)\('(\w+)'\)", text))
    assert keys <= set(labels.BEZEICHNUNGEN)
    used = json.dumps([file.read_text(encoding="utf-8") for file in (public / "hornet").glob("*.js")], ensure_ascii=False)
    indirect = {key for key in labels.BEZEICHNUNGEN if f"'{key}'" in used} | {f"{liste}_kurz" for liste in labels.LISTEN}
    assert set(labels.BEZEICHNUNGEN) - keys - indirect == {"situation_kurz"}   # nur im ODS- und CSV-Export

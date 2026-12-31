"""Formulierungsvorschläge für Projektreferenzen, das LLM wird simuliert."""

import json

import httpx
import pytest

from app.hornet import formulierung

NOTIZ = "altes system 1.500 user, wartung teuer"


def answer(content):
    return lambda _r: httpx.Response(200, json={"message": {"content": json.dumps(content)}})


def post(llm, feld="situation", text=NOTIZ):
    return llm["client"].post("/api/formulierungen", json={"feld": feld, "text": text})


def test_drei_fassungen_passend_zum_feld(llm):
    llm["answer"] = answer({"knapp": "Teures Altsystem", "sachlich": "Das Altsystem mit 1500 Nutzenden\nwar teuer.", "professionell": "Seit 2019 zu teuer."})
    r = post(llm)
    assert r.status_code == 200, r.text
    assert r.json() == {"vorschlaege": [
        {"fassung": "Knapp", "text": "Teures Altsystem", "neueZahlen": []},
        {"fassung": "Sachlich", "text": "Das Altsystem mit 1500 Nutzenden\nwar teuer.", "neueZahlen": []},
        {"fassung": "Professionell", "text": "Seit 2019 zu teuer.", "neueZahlen": ["2019"]},
    ]}
    payload = json.loads(llm["calls"][0].content)
    assert "Ausgangssituation des Kunden" in payload["messages"][0]["content"]
    assert payload["messages"][1]["content"] == f"<text>{NOTIZ}</text>"
    assert payload["format"] == formulierung.SCHEMA
    # drei Fassungen brauchen mehr Platz als eine Korrektur
    assert payload["options"]["num_predict"] == 1024 + 3 * len(NOTIZ)


def test_englisches_formular(llm):
    llm["answer"] = answer({"knapp": "Expensive legacy system"})
    r = llm["client"].post("/api/formulierungen", json={"feld": "situation", "text": NOTIZ}, headers={"X-Language": "en"})
    assert r.json()["vorschlaege"][0]["text"] == "Expensive legacy system"
    assert "in fehlerfreiem Englisch" in json.loads(llm["calls"][0].content)["messages"][0]["content"]


def test_unbrauchbares_faellt_weg(llm):
    llm["answer"] = answer({"knapp": "Neues\nPortal", "sachlich": "Neues Portal", "professionell": "x" * 201})
    assert [v["text"] for v in post(llm, "name").json()["vorschlaege"]] == ["Neues Portal"]


@pytest.mark.parametrize("content", [{}, {"knapp": " ", "sachlich": 1}, {"knapp": NOTIZ}])
def test_kein_brauchbarer_vorschlag(llm, content):
    llm["answer"] = answer(content)
    assert post(llm).status_code == 502


def test_ungueltige_eingaben(llm):
    for feld, text in (("kunde", "x"), (None, "x"), (["name"], "x"), ("name", " "), ("name", 1), ("loesung", "x" * 4001)):
        assert post(llm, feld, text).status_code == 400
    assert llm["client"].post("/api/formulierungen", json=["name"]).status_code == 400
    assert llm["calls"] == []

"""Übersetzung eines Feldes, das LLM wird simuliert."""

import json

import httpx
import pytest

from app import translate


def answer(text):
    return lambda _r: httpx.Response(200, json={"message": {"content": json.dumps({"translation": text})}})


@pytest.mark.parametrize("lang, direction", [("de", "von Englisch nach Deutsch"), ("en", "von Deutsch nach Englisch")])
def test_zielsprache(llm, lang, direction):
    llm["answer"] = answer("Zeile 1\nZeile 2")
    r = llm["client"].post("/api/translate", json={"lang": lang, "text": "Line 1\nLine 2"})
    assert r.status_code == 200, r.text
    assert r.json() == {"text": "Zeile 1\nZeile 2"}
    payload = json.loads(llm["calls"][0].content)
    assert direction in payload["messages"][0]["content"]
    assert payload["format"] == translate.SCHEMA


def test_markierung_wird_entfernt(llm):
    llm["answer"] = answer("<text>Leitung des Teams</text>")
    assert llm["client"].post("/api/translate", json={"lang": "de", "text": "Managed the team"}).json() == {"text": "Leitung des Teams"}


@pytest.mark.parametrize("text", ["", "  ", "Managed the team"])
def test_keine_uebersetzung_geliefert(llm, text):
    llm["answer"] = answer(text)
    r = llm["client"].post("/api/translate", json={"lang": "de", "text": "Managed the team"})
    assert r.status_code == 502 and "keine Übersetzung" in r.json()["detail"]


def test_ungueltige_eingaben(llm):
    for body in ({"lang": "fr", "text": "x"}, {"lang": "de", "text": " "}, {"lang": "de", "text": "x" * 6001}, ["de"]):
        assert llm["client"].post("/api/translate", json=body).status_code == 400
    assert llm["calls"] == []

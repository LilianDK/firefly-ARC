"""Übersetzung der Texte eines Abschnitts, das LLM wird simuliert."""

import json

import httpx
import pytest

from app.db import database


def answer(content):
    return lambda _r: httpx.Response(200, json={"message": {"content": json.dumps(content)}})


def post(llm, texts, lang="de"):
    return llm["client"].post("/api/translate", json={"lang": lang, "texts": texts})


@pytest.mark.parametrize("lang, target", [("de", "nach Deutsch"), ("en", "nach Englisch")])
def test_zielsprache_und_schluessel(llm, lang, target):
    texts = {"position_1": "Entwickler", "description_2": "Zeile 1\nZeile 2"}
    llm["answer"] = answer({"position_1": "Developer", "description_2": "Line 1\nLine 2", "erfunden": "x"})
    r = post(llm, texts, lang)
    assert r.status_code == 200, r.text
    assert r.json() == {"texts": {"position_1": "Developer", "description_2": "Line 1\nLine 2"}}
    payload = json.loads(llm["calls"][0].content)
    assert target in payload["messages"][0]["content"]
    assert json.loads(payload["messages"][1]["content"].removeprefix("<text>").removesuffix("</text>")) == texts
    assert payload["format"]["required"] == list(texts)


def test_ausgelassenes_fehlt(llm):
    llm["answer"] = answer({"a": "Leitung", "b": " ", "c": 1})
    assert post(llm, {"a": "Lead", "b": "x", "c": "y", "d": "z"}).json() == {"texts": {"a": "Leitung"}}


@pytest.mark.parametrize("content", [{}, {"a": ""}, ["x"], "x"])
def test_keine_uebersetzung_geliefert(llm, content):
    llm["answer"] = answer(content)
    assert post(llm, {"a": "Managed the team"}).status_code == 502


def test_ungueltige_eingaben(llm):
    assert post(llm, {"a": "x"}, "fr").status_code == 400
    for texts in (None, {}, ["x"], {"a": " "}, {"a": 1}, {"a b": "x"}, {"a": "x" * 12001}, {f"a{i}": "x" for i in range(61)}):
        assert post(llm, texts).status_code == 400
    assert llm["client"].post("/api/translate", json=["de"]).status_code == 400
    assert llm["calls"] == []


def test_herkunft_ohne_texte(llm):
    """Ein Eintrag je Durchgang, nur für die Person selbst und ohne ein Wort aus dem Lebenslauf."""
    client, sammlung = llm["client"], database.profile_translations
    client.portal.call(sammlung.delete_many, {})
    llm["answer"] = answer({"a": "Geheime Leitung"})
    for _ in range(2):
        assert client.post("/api/translate", json={"lang": "de", "source": "en", "run": "r-1", "texts": {"a": "Secret lead"}}).status_code == 200
    eintraege = client.get("/api/translations").json()
    assert len(eintraege) == 1
    assert (eintraege[0]["source"], eintraege[0]["target"], eintraege[0]["count"], eintraege[0]["model"]) == ("en", "de", 2, "qwen2.5:7b")
    assert eintraege[0]["at"] and eintraege[0]["prompt_version"] and eintraege[0]["user"]
    gespeichert = client.portal.call(sammlung.find_one, {})
    assert "Geheime" not in str(gespeichert) and "Secret" not in str(gespeichert)
    llm["answer"] = lambda _r: httpx.Response(500)   # gescheitert: kein Eintrag
    client.post("/api/translate", json={"lang": "de", "run": "r-2", "texts": {"a": "x"}})
    assert len(client.get("/api/translations").json()) == 1
    assert client.post("/api/translate", json={"lang": "de", "run": "../x", "texts": {"a": "x"}}).status_code == 400
    client.portal.call(sammlung.delete_many, {})

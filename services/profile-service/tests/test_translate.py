"""Übersetzung der Texte eines Abschnitts, das LLM wird simuliert."""

import json

import httpx
import pytest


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

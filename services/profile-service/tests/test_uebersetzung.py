"""Projektreferenzen auf Deutsch und Englisch: beide Richtungen, Herkunft, Nachholen ohne Modell."""

import logging

import httpx
import pytest

from app import bilingual, llm_settings
from app.db import database
from app.hornet import uebersetzung

DE = "Der Kunde betreibt 120 Server in zwei Rechenzentren."
EN = "The customer runs 120 servers in two data centres."
EN2 = "The customer has moved all 120 servers to one site."
DE2 = "Der Kunde hat alle 120 Server an einen Standort verlegt."
ANSWERS = {DE: EN, EN2: DE2}
ENGLISH = {"X-Language": "en"}


def source(prompt: str) -> str:
    return prompt.split("<text>\n", 2)[-1].rsplit("\n</text>", 1)[0]


@pytest.fixture()
def refs(references, monkeypatch):
    client, add = references

    def run(ask=lambda prompt: ANSWERS[source(prompt)]):
        monkeypatch.setattr(uebersetzung.speicher, "run", lambda coroutine: client.portal.call(lambda: _wait(coroutine)))
        return bilingual.Worker(uebersetzung.speicher, ask, lambda: "testmodell").run_once()

    def get(ref, lang="de"):
        return client.get(f"/api/referenzen/{ref['id']}", headers={"X-Language": lang}).json()

    return client, add, run, get


async def _wait(coroutine):
    return await coroutine


def test_beide_richtungen(refs, reference):
    client, add, run, get = refs
    ref = add(situation=DE)
    assert ref["uebersetzung"]["situation"] == {"source": "de", "state": "pending"}
    assert get(ref, "en")["situation"] == DE   # noch keine Übersetzung: das Original
    assert run() == 1
    assert (get(ref, "en")["situation"], get(ref)["situation"]) == (EN, DE)

    changed = client.put(f"/api/referenzen/{ref['id']}", json={**reference, "situation": EN2, "geaendert": ["situation"]}, headers=ENGLISH).json()
    assert (changed["situation"], changed["uebersetzung"]["situation"]) == (EN2, {"source": "en", "state": "pending"})
    assert get(ref)["situation"] == DE         # bis zur Übersetzung bleibt die alte Fassung stehen
    assert run() == 1
    assert (get(ref)["situation"], get(ref, "en")["situation"]) == (DE2, EN2)
    assert run() == 0                          # eine Übersetzung löst keine weitere aus

    log = client.get(f"/api/referenzen/{ref['id']}/uebersetzungen").json()
    assert [(e["feld"], e["source"], e["de"], e["en"], e["model"], e["prompt_version"], e["user"]) for e in log] == [
        ("situation", "en", DE2, EN2, "testmodell", "1", "mitarbeiter"), ("situation", "de", DE, EN, "testmodell", "1", "mitarbeiter")]
    client.delete(f"/api/referenzen/{ref['id']}")
    assert client.portal.call(database.translation_log.count_documents, {}) == 0


def test_unveraenderte_texte_bleiben(refs, reference):
    client, add, run, get = refs
    ref = add(situation=DE)
    run()
    # Das englische Formular war schon offen, bevor die Übersetzung fertig wurde, und zeigt noch den deutschen Text
    body = {**reference, "situation": DE, "beschreibung": "x" * 1600, "geaendert": []}
    assert client.put(f"/api/referenzen/{ref['id']}", json=body, headers=ENGLISH).status_code == 200
    assert (get(ref, "en")["situation"], get(ref)["situation"], get(ref)["beschreibung"]) == (EN, DE, "Kurz")
    assert run() == 0


def test_ohne_modell_und_spaeter_nachgeholt(refs):
    _, add, run, get = refs
    ref = add(situation=DE)
    assert run(lambda prompt: None) == 0
    assert get(ref, "en")["uebersetzung"]["situation"]["state"] == "pending"
    assert run() == 1


def test_waehrend_der_uebersetzung_geaendert(refs, reference):
    client, add, run, get = refs
    ref = add(situation=DE)

    def slow(_prompt):
        client.put(f"/api/referenzen/{ref['id']}", json={**reference, "situation": ""})
        return EN

    assert run(slow) == 0
    assert get(ref, "en")["situation"] == ""


def test_bestand_wird_nachgetragen(refs):
    client, add, run, get = refs
    ref = add(situation=DE)
    client.portal.call(database.references.update_many, {}, {"$unset": {"translations": ""}})
    assert run() == 1
    assert get(ref, "en")["situation"] == EN


def test_serverprotokoll_ohne_inhalt(refs, caplog):
    _, add, run, _ = refs
    add(situation=DE)
    with caplog.at_level(logging.INFO, "translation"):
        run()
    assert "de->en model=testmodell prompt=1" in caplog.text
    assert "Kunde" not in caplog.text and "customer" not in caplog.text


@pytest.mark.parametrize("settings, answer", [
    (llm_settings.LlmSettings("ollama", "http://ollama:11434", "m"), {"message": {"content": "<think>x</think> Hallo"}}),
    (llm_settings.LlmSettings("openai", "http://llm/v1", "m"), {"choices": [{"message": {"content": "Hallo"}}]}),
])
def test_anfrage_an_das_modell(llm, settings, answer):
    llm["settings"]["value"] = settings
    llm["answer"] = lambda request: httpx.Response(200, json=answer)
    assert llm["client"].portal.call(uebersetzung._ask, "Übersetze") == "Hallo"
    llm["answer"] = lambda request: httpx.Response(500)
    assert llm["client"].portal.call(uebersetzung._ask, "Übersetze") is None

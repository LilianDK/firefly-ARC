"""Projektreferenzen mit dem eigenen Profil verknüpfen: suchen und nachschlagen."""

import pytest

from app import config
from app.hornet import linking


def test_suche(references):
    client, add = references
    add(name="Portal Nord", kunde="Kunde (fiktiv)", von="2025-03", bis="2026-02")
    add(name="Portal Süd", kunde="Kunde (fiktiv)", von="2026-01", laufend=True, klassifizierung="Streng vertraulich")
    add(name="Archiv", kunde="Andere")
    body = client.get("/api/hornet/projects", params={"q": " portal KUNDE "}).json()
    assert body["total"] == 2
    second, first = body["projects"]   # neueste zuerst
    assert (first["title"], first["from"], first["to"], first["current"]) == ("Portal Nord", "2025-03", "2026-02", False)
    assert first["context"] == {"situation": "Alt", "challenges": "Viele", "solution": "Neu"}
    assert first["confidential"] is False
    assert second["confidential"] is True and second["current"] is True
    # Volumen und SharePoint-Link gehören nicht ins Profil
    assert "386000" not in str(body) and "sharepoint" not in str(body)


def test_sonderzeichen_sind_kein_suchmuster(references):
    client, add = references
    add(name="C++ (alt)")
    add(name="Java")
    for q, total in (("c++", 1), ("(alt)", 1), (".*", 0), ("[", 0)):
        assert client.get("/api/hornet/projects", params={"q": q}).json()["total"] == total


def test_suche_begrenzt_treffer(references):
    client, add = references
    for i in range(linking.MAX_RESULTS + 3):
        add(name=f"Projekt {i}")
    body = client.get("/api/hornet/projects").json()
    assert len(body["projects"]) == linking.MAX_RESULTS and body["total"] == linking.MAX_RESULTS + 3


def test_nachschlagen(references):
    client, add = references
    ref = add()
    body = client.post("/api/hornet/projects/lookup", json={"ids": [ref["id"], "weg", ref["id"]]}).json()
    assert [p["id"] for p in body["projects"]] == [ref["id"]]
    assert body["missing"] == ["weg"]
    assert client.post("/api/hornet/projects/lookup", json={"ids": []}).json() == {"projects": [], "missing": []}
    for bad in ({"ids": "id1"}, {"ids": [1]}, [], {}):
        assert client.post("/api/hornet/projects/lookup", json=bad).status_code == 400


@pytest.mark.parametrize("path", ["/api/hornet/projects", "/api/referenzen", "/api/export.csv", "/api/pflege/abteilungen"])
def test_ohne_anmeldung(references, monkeypatch, path):
    client, _ = references
    monkeypatch.setattr(config, "DEFAULT_USER_ID", "")
    assert client.get(path).status_code == 401

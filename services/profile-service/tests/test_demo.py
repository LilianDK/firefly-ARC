"""Dummy-Daten: vollständig, stimmig verknüpft, und beim Entfernen bleibt alles andere stehen."""

from app import demo

from .test_api import PROFILE, _wipe

AREAS = ("Informationssicherheit", "Projektmanagement", "Trustworthy AI", "Programmierung", "KI-Entwicklung", "Souveräne Cloud")


def test_umfang_und_kenntnisse():
    profiles, references = demo.read()
    assert (len(profiles), len(references)) == (15, 20)
    for profile in profiles:
        skills = profile["de"]["digitalSkills"]["text"]
        assert all(f"{area}: " in skills for area in AREAS), profile["ownerId"]


def test_verknuepfungen_entsprechen_den_referenzen():
    profiles, references = demo.read()
    known = {ref["_id"]: ref for ref in references}
    for profile in profiles:
        for lang in ("de", "en"):
            linked = [p for p in profile[lang]["projects"] if "hornet" in p]
            assert linked, profile["ownerId"]
            for item in linked:
                ref = known[item["hornet"]["id"]]
                assert (item["title"], item["from"], item["to"], item["current"]) == (
                    ref["name"], ref["von"], ref["bis"], ref["laufend"])
                public = ref["klassifizierung"] in ("Öffentlich", "Intern")
                assert item["hornet"]["customer"] == (ref["kunde"] if public else "")


def test_laden_und_entfernen(references):
    api, add = references
    api.portal.call(_wipe)
    own = add(name="Echtes Projekt")
    api.put("/api/me", json=PROFILE)

    for _ in range(2):   # zweimal laden ändert nichts an der Anzahl
        api.portal.call(demo.load)
        assert len(api.get("/api/referenzen").json()) == 21
    mine = api.get("/api/me", headers={"X-User-Id": "demo-miriam-falkenrath"}).json()
    assert mine["de"]["personal"]["lastName"] == "Falkenrath"
    ids = [p["hornet"]["id"] for p in mine["de"]["projects"]]
    assert api.post("/api/hornet/projects/lookup", json={"ids": ids}).json()["missing"] == []

    api.portal.call(demo.remove)
    assert [r["id"] for r in api.get("/api/referenzen").json()] == [own["id"]]
    assert api.get("/api/me", headers={"X-User-Id": "demo-miriam-falkenrath"}).status_code == 404
    assert api.get("/api/me").status_code == 200
    api.portal.call(_wipe)
    # Die nächste echte Referenz bekommt die nächste laufende Nummer
    assert int(add()["refnr"][-4:]) == int(own["refnr"][-4:]) + 1

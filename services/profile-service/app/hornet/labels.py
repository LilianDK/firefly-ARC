"""Ausgelieferte Bezeichnungen und Auswahllisten der Projektreferenzen, dazu Formate und Feldlängen.

Bezeichnungen und Listen ändern Admins in der Oberfläche (begriffe.py). Hier steht, was ohne Änderung gilt.
"""
import re

# Bezeichnungen: Schlüssel -> (Deutsch, Englisch). „_kurz“ gilt dort, wo wenig Platz ist (Tabelle, Filter, Export).
BEZEICHNUNGEN = {
    "abschnitt_1": ("Wer erfasst", "Recorded by"),
    "abteilung": ("Informationsquelle", "Information source"),
    "klassifizierung": ("Informationsklassifizierung", "Information classification"),
    "klassifizierung_kurz": ("Klassifizierung", "Classification"),
    "abschnitt_2": ("Projekt", "Project"),
    "name": ("Projektname", "Project name"),
    "name_kurz": ("Titel", "Title"),
    "kunde": ("Auftraggeber", "Client"),
    "abschnitt_3": ("Zeitraum und Umfang", "Period and scope"),
    "zeitraum": ("Zeitraum", "Period"),
    "zeitraum_kurz": ("Laufzeit", "Duration"),
    "von": ("Von", "From"),
    "bis": ("Bis", "To"),
    "laufend": ("Projekt läuft noch", "Project is still running"),
    "volumen": ("Volumen", "Volume"),
    "abschnitt_4": ("Einordnung", "Categorisation"),
    "kritis": ("KRITIS-Sektor", "Critical infrastructure sector"),
    "kritis_kurz": ("Sektor", "Sector"),
    "themen": ("Themen", "Topics"),
    "themen_kurz": ("Thema", "Topic"),
    "abschnitt_5": ("Inhalt", "Content"),
    "beschreibung": ("Kurze Projektbeschreibung", "Short project description"),
    "beschreibung_kurz": ("Projektbeschreibung", "Project description"),
    "situation": ("Ausgangssituation des Kunden", "Client’s initial situation"),
    "situation_kurz": ("Ausgangssituation", "Initial situation"),
    "herausforderungen": ("Herausforderungen", "Challenges"),
    "loesung": ("Lösung", "Solution"),
    "sonstiges": ("Sonstiges", "Other"),
}

# Auswahllisten: feste Kennung -> (Deutsch, Englisch). Die Kennung bleibt, auch wenn Admins den Namen ändern.
LISTEN = {
    # Informationsklassifizierung, aufsteigend nach Schutzbedarf
    "klassifizierung": {
        "oeffentlich": ("Öffentlich", "Public"),
        "intern": ("Intern", "Internal"),
        "vertraulich": ("Vertraulich", "Confidential"),
        "streng-vertraulich": ("Streng vertraulich", "Strictly confidential"),
    },
    # Themen: mehrere je Referenz möglich
    "themen": {
        "informationssicherheit": ("Informationssicherheit", "Information security"),
        "softwareentwicklung": ("Softwareentwicklung", "Software development"),
        "trustworthy-ai": ("Trustworthy AI", "Trustworthy AI"),
        "souveraene-cloud": ("Souveräne Cloud", "Sovereign cloud"),
    },
    # KRITIS-Sektor: genau einer je Referenz
    "kritis": {
        "energie": ("Energie", "Energy"),
        "wasser": ("Wasser", "Water"),
        "ernaehrung": ("Ernährung", "Food"),
        "it-und-tk": ("IT und TK", "IT and telecommunications"),
        "gesundheit": ("Gesundheit", "Health"),
        "finanzen-und-versicherungen": ("Finanz- und Versicherungswesen", "Finance and insurance"),
        "transport-und-verkehr": ("Transport und Verkehr", "Transport and traffic"),
        "staat-und-verwaltung": ("Staat und Verwaltung", "Government and administration"),
        "medien-und-kultur": ("Medien und Kultur", "Media and culture"),
        "siedlungsabfallentsorgung": ("Siedlungsabfallentsorgung", "Municipal waste disposal"),
        "kein-kritis": ("Kein KRITIS", "Not critical infrastructure"),
    },
}
# Gilt, wenn eine Referenz nichts angibt. Diese Einträge lassen sich nicht ausblenden
STANDARD = {"klassifizierung": "intern", "kritis": "kein-kritis"}
# Nur bei diesen Einstufungen kommen Auftraggeber und Beschreibung in den Lebenslauf, bei jeder anderen nicht
OFFEN_IM_LEBENSLAUF = ("oeffentlich", "intern")
MAX_NAME = 80       # Zeichen je Bezeichnung und Listeneintrag
MAX_EINTRAEGE = 100  # je Liste

# Monatsangabe "JJJJ-MM" oder nur ein Jahr "JJJJ"
MONTH = re.compile(r"^\d{4}(-(0[1-9]|1[0-2]))?$")

# Höchstlängen der Textfelder. Die Eingabefelder in frontend/public/index.html haben dieselben Grenzen (maxlength).
MAX_LAENGE = {"name": 200, "kunde": 200, "beschreibung": 1500, "situation": 8000, "herausforderungen": 8000,
              "loesung": 8000, "sonstiges": 8000, "abteilung": 40}

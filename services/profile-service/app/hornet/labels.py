"""Feste Auswahllisten und Formate, die Backend und Oberfläche teilen.

Wer hier etwas ändert, muss dieselbe Liste in frontend/public/hornet/config.js anpassen.
"""
import re

# KRITIS-Sektor: genau einer je Referenz
KRITIS = ("Energie", "Wasser", "Ernährung", "IT und TK", "Gesundheit", "Finanz- und Versicherungswesen",
          "Transport und Verkehr", "Staat und Verwaltung", "Medien und Kultur", "Siedlungsabfallentsorgung", "Kein KRITIS")
KEIN_KRITIS = "Kein KRITIS"

# Themen: mehrere je Referenz möglich
THEMEN = ("Informationssicherheit", "Softwareentwicklung", "Trustworthy AI", "Souveräne Cloud")

# Informationsklassifizierung, aufsteigend nach Schutzbedarf
KLASSIFIZIERUNGEN = ("Öffentlich", "Intern", "Vertraulich", "Streng vertraulich")
STANDARD_KLASSIFIZIERUNG = "Intern"

# Monatsangabe "JJJJ-MM" oder nur ein Jahr "JJJJ"
MONTH = re.compile(r"^\d{4}(-(0[1-9]|1[0-2]))?$")

# Höchstlängen der Textfelder. Die Eingabefelder in frontend/public/index.html haben dieselben Grenzen (maxlength).
MAX_LAENGE = {"name": 200, "kunde": 200, "beschreibung": 1500, "situation": 8000, "herausforderungen": 8000,
              "loesung": 8000, "sonstiges": 8000, "abteilung": 40, "sharepoint": 2000}

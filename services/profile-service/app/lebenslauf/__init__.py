"""Lebenslauf als Datei zum Herunterladen: ODT und PDF.

Was im Lebenslauf steht und wie es heißt, bestimmt allein die Vorschau im Browser (``preview.js``).
``cv-document.js`` liest sie aus und schickt den Inhalt als ``Document`` (``models.py``) her, hier
entsteht daraus nur noch die Datei. Neue Felder brauchen deshalb hier keine Änderung.
"""

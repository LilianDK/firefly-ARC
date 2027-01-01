"""Den Lebenslauf aus der Vorschau als Datei herunterladen."""

from urllib.parse import quote

from fastapi import APIRouter, Depends, Response

from .. import yaml_datei
from ..auth import current_user
from ..lebenslauf import odt, pdf
from ..lebenslauf.models import Daten, Document

router = APIRouter(dependencies=[Depends(current_user)])


def _attachment(data: bytes, media_type: str, name: str) -> Response:
    ascii_name = name.encode("ascii", "replace").decode().replace("?", "_")
    return Response(data, media_type=media_type, headers={
        "Content-Disposition": f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(name)}"})


# Ohne async: Das Setzen rechnet und läuft deshalb im Threadpool
@router.post("/api/lebenslauf.odt")
def download_odt(doc: Document):
    """Lebenslauf als OpenDocument-Text, z. B. für LibreOffice und Word. Gespeichert wird nichts."""
    return _attachment(odt.render(doc), odt.MIME, doc.filename("odt"))


@router.post("/api/lebenslauf.pdf")
def download_pdf(doc: Document):
    """Lebenslauf als PDF. Gespeichert wird nichts."""
    return _attachment(pdf.render(doc), "application/pdf", doc.filename("pdf"))


@router.post("/api/lebenslauf.yaml")
def download_yaml(daten: Daten):
    """Angaben des Lebenslaufs als YAML, zum Weiterverarbeiten mit anderen Programmen. Gespeichert wird nichts."""
    return _attachment(yaml_datei.dump(daten.lebenslauf), yaml_datei.MIME, daten.filename("yaml"))

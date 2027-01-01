"""Gemeinsames für OpenDocument-Dateien (.odt, .ods): Namensräume und das Zip drumherum, ohne Zusatzpakete."""

import io
import zipfile

NAMESPACES = " ".join(f'xmlns:{prefix}="{uri}"' for prefix, uri in {
    **{p: f"urn:oasis:names:tc:opendocument:xmlns:{n}:1.0" for p, n in {
        "office": "office", "style": "style", "text": "text", "table": "table", "draw": "drawing", "meta": "meta",
        "fo": "xsl-fo-compatible", "svg": "svg-compatible", "config": "config"}.items()},
    "xlink": "http://www.w3.org/1999/xlink",
    "dc": "http://purl.org/dc/elements/1.1/",
}.items())
XML_HEAD = '<?xml version="1.0" encoding="UTF-8"?>'
_TYPES = {"xml": "text/xml", "jpg": "image/jpeg"}


def _manifest(mime: str, files: dict[str, bytes | str]) -> str:
    entries = "".join(f'<manifest:file-entry manifest:full-path="{name}" manifest:media-type="{_TYPES[name.rsplit(".", 1)[1]]}"/>' for name in files)
    return (f'{XML_HEAD}<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.3">'
            f'<manifest:file-entry manifest:full-path="/" manifest:version="1.3" manifest:media-type="{mime}"/>{entries}</manifest:manifest>')


def package(mime: str, files: dict[str, bytes | str]) -> bytes:
    """Fertige Datei aus ihren Bestandteilen: Name im Zip -> Inhalt."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        # Muss als Erstes und unkomprimiert in der Datei stehen
        z.writestr("mimetype", mime, zipfile.ZIP_STORED)
        for name, content in files.items():
            z.writestr(name, content)
        z.writestr("META-INF/manifest.xml", _manifest(mime, files))
    return buf.getvalue()

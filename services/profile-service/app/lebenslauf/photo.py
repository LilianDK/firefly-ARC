"""Foto für ODT und PDF: wie in der Vorschau auf das Format 110 × 140 beschnitten."""

import base64
import binascii
import io
import logging

from PIL import Image, ImageOps

log = logging.getLogger("profile-service")

WIDTH_MM, HEIGHT_MM = 29, 37
SIZE = (440, 560)
MAX_PIXELS = 40_000_000


def jpeg(data_url: str) -> bytes | None:
    """Bild aus einer data:-Adresse als JPEG. None, wenn es keines gibt oder es nicht lesbar ist."""
    head, _, data = data_url.partition(",")
    if not head.startswith("data:image/") or not head.endswith(";base64"):
        return None
    try:
        image = Image.open(io.BytesIO(base64.b64decode(data)), formats=("JPEG", "PNG", "WEBP", "GIF"))
        if image.width * image.height > MAX_PIXELS:
            raise ValueError("zu groß")
        image = ImageOps.fit(ImageOps.exif_transpose(image).convert("RGBA"), SIZE)
        paper = Image.new("RGB", SIZE, "white")
        paper.paste(image, mask=image)
    except (OSError, ValueError, SyntaxError, binascii.Error, Image.DecompressionBombError) as exc:
        log.warning("Foto im Lebenslauf nicht lesbar: %s", exc)
        return None
    out = io.BytesIO()
    paper.save(out, "JPEG", quality=88)
    return out.getvalue()

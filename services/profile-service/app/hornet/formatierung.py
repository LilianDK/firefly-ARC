"""Zeitraum, Volumen und Dateinamen als Text (für Word-Steckbrief und Downloads)."""
from __future__ import annotations

import re


def fmt_monat(m: str) -> str:
    """"2024-03" -> "03/2024", "2024" bleibt "2024"."""
    if not m:
        return ""
    return f"{m[5:7]}/{m[:4]}" if len(m) == 7 else m


def fmt_zeitraum(r: dict) -> str:
    return f"{fmt_monat(r['von'])} – {'heute' if r['laufend'] else fmt_monat(r['bis'])}"


def fmt_volumen(r: dict) -> str:
    """"420 PT · 95.000 €", oder nur der angegebene Teil."""
    teile = []
    if r.get("volumenPT") is not None:
        pt = f"{r['volumenPT']:,.1f}".rstrip("0").rstrip(".")
        teile.append(pt.replace(",", "X").replace(".", ",").replace("X", ".") + " PT")
    if r.get("volumenEUR") is not None:
        teile.append(f"{r['volumenEUR']:,.0f} €".replace(",", "."))
    return " · ".join(teile) or "–"


def slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9ÄÖÜäöüß-]+", "-", text).strip("-")[:60]

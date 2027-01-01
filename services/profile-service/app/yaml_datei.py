"""YAML zum Herunterladen: Umlaute lesbar, Reihenfolge wie übergeben, mehrzeilige Texte als Block."""

import yaml

MIME = "application/yaml"


class _Dumper(yaml.SafeDumper):
    def ignore_aliases(self, data) -> bool:
        return True   # gleiche Werte ausschreiben statt mit &id001 zu verweisen


def _text(dumper: yaml.SafeDumper, value: str) -> yaml.Node:
    return dumper.represent_scalar("tag:yaml.org,2002:str", value, style="|" if "\n" in value else None)


_Dumper.add_representer(str, _text)


def dump(data: object) -> bytes:
    return yaml.dump(data, Dumper=_Dumper, allow_unicode=True, sort_keys=False, width=120, encoding="utf-8")

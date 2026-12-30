"""Bausteine für die JSON-Schemas, nach denen das LLM antworten soll."""

from typing import Any, Iterable


def _described(schema: dict, description: str) -> dict:
    return {**schema, "description": description} if description else schema


def text(description: str = "") -> dict:
    return _described({"type": "string"}, description)


def boolean(description: str = "") -> dict:
    return _described({"type": "boolean"}, description)


def choice(values: Iterable[str], description: str = "") -> dict:
    return _described({"type": "string", "enum": list(values)}, description)


def array(items: dict, description: str = "") -> dict:
    return _described({"type": "array", "items": items}, description)


def obj(properties: dict[str, dict]) -> dict:
    """Objekt mit genau diesen Schlüsseln, alle Pflicht."""
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


def conform(value: Any, schema: dict) -> Any:
    """Antwort an das Schema angleichen, denn nicht jeder Server erzwingt es.

    Fehlende Schlüssel bleiben weg, unbekannte entfallen, falsche Typen werden soweit möglich umgewandelt.
    """
    kind = schema["type"]
    if kind == "object":
        return _conform_object(value, schema["properties"])
    if kind == "array":
        items = value if isinstance(value, list) else [] if value in (None, "") else [value]
        return [conform(item, schema["items"]) for item in items]
    if kind == "boolean":
        return value.strip().lower() in ("true", "ja", "yes") if isinstance(value, str) else value is True
    if isinstance(value, list):
        value = "\n".join(str(v) for v in value if isinstance(v, (str, int, float)))
    result = str(value) if isinstance(value, (str, int, float)) and not isinstance(value, bool) else ""
    return result if result in schema.get("enum", [result]) else ""


def _conform_object(value: Any, properties: dict[str, dict]) -> dict:
    if isinstance(value, dict):
        return {key: conform(value[key], schema) for key, schema in properties.items() if key in value}
    # Text statt Objekt, z. B. ein Listeneintrag nur mit der Bezeichnung: gehört ins erste Feld
    first, schema = next(iter(properties.items()))
    return {first: conform(value, schema)} if value and schema["type"] == "string" else {}

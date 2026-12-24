"""Bausteine für die JSON-Schemas, nach denen das LLM antworten soll."""

from typing import Iterable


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

"""Helpers for the strict JSON schemas the model must answer in."""

STR = {"type": "string"}
INT = {"type": "integer"}
BOOL = {"type": "boolean"}


def array_of(item):
    return {"type": "array", "items": item}


def strict(properties):
    return {"type": "object", "additionalProperties": False, "required": list(properties), "properties": properties}

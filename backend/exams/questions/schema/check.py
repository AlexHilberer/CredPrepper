"""Checks the shape of a v2 question: fields, their types, unknown names; the deeper rules are the
editor's validators (see paths.py).
"""

from exams.questions.schema.fields import COMMON, LAYOUTS, REQUIRED, TYPES

# field spec (the order of SPEC is the order of the fields the model sees): "str", "bool", "int", "strs" (list of text), ("objs", {field: spec}) (list of objects) or ("enum", values)
COMMON_SPEC = {
    "type": "str",
    "text": "str",
    "area": "str",
    "case_study": "str",
    "explanation": "str",
    "source_url": "str",
    "source_number": "int",
    "retired": "bool",
    "notes": "strs",
}
SPEC = {
    "choice": {"choices": ("objs", {"text": "str", "correct": "bool"})},
    "dropdown": {
        "layout": ("enum", LAYOUTS),
        "template": "str",
        "blanks": ("objs", {"id": "str", "label": "str", "options": "strs", "correct": "str"}),
    },
    "matching": {
        "reuse": "bool",
        "layout": ("enum", LAYOUTS),
        "template": "str",
        "items": "strs",
        "targets": ("objs", {"id": "str", "label": "str", "correct": "str"}),
    },
    "ordering": {"steps": "strs", "distractors": "strs"},
    "statements": {"columns": "strs", "statements": ("objs", {"text": "str", "correct": "str"})},
    "reveal": {"answer": "str"},
}


def join(path, name):
    return f"{path}.{name}" if path else name


def check_value(value, spec, path, errors):
    kind = spec if isinstance(spec, str) else spec[0]
    if kind == "str" and not isinstance(value, str):
        errors[path] = "Must be text."
    elif kind == "bool" and not isinstance(value, bool):
        errors[path] = "Must be true or false."
    elif kind == "int" and (type(value) is not int):
        errors[path] = "Must be a whole number."
    elif kind == "strs" and not (isinstance(value, list) and all(isinstance(item, str) for item in value)):
        errors[path] = "Must be a list of texts."
    elif kind == "enum" and value not in spec[1]:
        errors[path] = f"Must be one of {', '.join(spec[1])}."
    elif kind == "objs":
        if not isinstance(value, list):
            errors[path] = "Must be a list."
            return
        for index, item in enumerate(value):
            where = f"{path}[{index}]"
            if not isinstance(item, dict):
                errors[where] = "Must be an object."
                continue
            for name, inner in item.items():
                if name not in spec[1]:
                    errors[join(where, name)] = f"Unknown field; use {', '.join(spec[1])}."
                else:
                    check_value(inner, spec[1][name], join(where, name), errors)


def check_question(question, path=""):
    """{path: message} for the problems in the shape of one question; empty when it is well formed."""
    errors = {}
    if not isinstance(question, dict):
        return {path or "question": "Must be an object."}
    kind = question.get("type")
    if kind not in TYPES:
        return {join(path, "type"): f"Choose one of {', '.join(TYPES)}."}
    allowed = COMMON | set(SPEC[kind])
    for name, value in question.items():
        if name not in allowed:
            errors[join(path, name)] = f"Unknown field for type {kind}; use {', '.join(sorted(allowed))}."
        else:
            check_value(value, COMMON_SPEC.get(name) or SPEC[kind][name], join(path, name), errors)
    for name in ("text", *REQUIRED[kind]):
        if name not in question:
            errors[join(path, name)] = "This field is required."
    if kind == "ordering" and isinstance(question.get("steps"), list) and len(question["steps"]) < 2:
        errors[join(path, "steps")] = "An ordering needs at least 2 steps."
    return errors

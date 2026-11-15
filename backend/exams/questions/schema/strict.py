"""The strict form of a v2 question for the model: every field of its type is present."""

from exams.questions.schema.check import SPEC

COMMON = {"explanation": ""}


def default_of(spec):
    if spec == "str":
        return ""
    if spec == "bool":
        return False
    return spec[1][0] if spec[0] == "enum" else []


def item_fields(spec):
    return spec[1] if isinstance(spec, tuple) and spec[0] == "objs" else None


DEFAULTS = {kind: {name: default_of(spec) for name, spec in fields.items()} for kind, fields in SPEC.items()}
ITEM_DEFAULTS = {
    name: {key: default_of(inner) for key, inner in item_fields(spec).items()}
    for fields in SPEC.values()
    for name, spec in fields.items()
    if item_fields(spec)
}
# fields that may be left out of the public form when they hold nothing
OPTIONAL = {"explanation", "layout", "template", "reuse", "distractors", "columns", "id", "label", "correct"}


def to_strict(question):
    """The question with every field of its type present (public form -> strict form)."""
    kind = question["type"]
    strict = {"type": kind, "text": question.get("text", ""), **COMMON, **DEFAULTS[kind]}
    for name in strict:
        if name in question and name != "type":
            strict[name] = question[name]
    for name, defaults in ITEM_DEFAULTS.items():
        if name in strict and isinstance(strict[name], list):
            strict[name] = [{**defaults, **item} for item in strict[name]]
    return strict


def compact(strict):
    """The public form of a strict question: fields that hold nothing are left out, a rows layout
    without template is the default.
    """
    question = {name: value for name, value in strict.items() if not (name in OPTIONAL and value in ("", [], False))}
    if question.get("layout") == "rows" and not question.get("template"):
        question.pop("layout")
    for name in ITEM_DEFAULTS:
        if isinstance(question.get(name), list):
            question[name] = [
                {key: value for key, value in item.items() if not (key in OPTIONAL and value in ("", [], False))}
                for item in question[name]
            ]
    return question

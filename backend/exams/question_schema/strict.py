"""The strict form of a v2 question, for the model: every field of its type is present, empty when it does not apply. `compact` turns it back into the public form."""

COMMON = {"explanation": ""}
DEFAULTS = {
    "choice": {"choices": []},
    "dropdown": {"layout": "rows", "template": "", "blanks": []},
    "matching": {"reuse": False, "layout": "rows", "template": "", "items": [], "targets": []},
    "ordering": {"steps": [], "distractors": []},
    "statements": {"columns": [], "statements": []},
    "reveal": {"answer": ""},
}
ITEM_DEFAULTS = {
    "choices": {"text": "", "correct": False},
    "blanks": {"id": "", "label": "", "options": [], "correct": ""},
    "targets": {"id": "", "label": "", "correct": ""},
    "statements": {"text": "", "correct": ""},
}
# fields that may be left out of the public form when they hold nothing
OPTIONAL = {"explanation", "layout", "template", "reuse", "distractors", "columns", "id", "label", "correct"}
KEEP_FALSE = {"correct": False}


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
    """The public form of a strict question: fields that hold nothing are left out, a rows layout without template is the default."""
    question = {name: value for name, value in strict.items() if not (name in OPTIONAL and value in ("", [], False))}
    if question.get("layout") == "rows" and not question.get("template"):
        question.pop("layout")
    for name in ITEM_DEFAULTS:
        if isinstance(question.get(name), list):
            question[name] = [{key: value for key, value in item.items() if not (key in OPTIONAL and value in ("", [], False))} for item in question[name]]
    return question

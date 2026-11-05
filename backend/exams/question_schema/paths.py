"""Translates the path of an error found by the editor's validators (internal payload) into the v2 path
the user wrote.
"""

import re

FIELD = {"stem": "text", "area_id": "area"}
SEGMENT = re.compile(r"[^.]+")


def v2_path(kind, internal, prefix=""):
    """`payload.blanks.2.answer` of a dropdown becomes `blanks[2].correct`; unknown paths are kept as they are."""
    parts = SEGMENT.findall(internal)
    if parts and parts[0] == "payload":
        parts = parts[1:]
    if not parts:
        return prefix or "question"
    head, rest = parts[0], parts[1:]
    index = f"[{rest[0]}]" if rest and rest[0].isdigit() else ""
    tail = rest[1:] if index else rest
    leaf = tail[0] if tail else ""
    if head in FIELD:
        name = FIELD[head]
    elif head == "answer_text":
        name = "answer"
    elif head == "choices" or head == "answers":
        name, leaf = "choices", leaf
    elif head == "blanks":
        name, leaf = "blanks", {"answer": "correct"}.get(leaf, leaf)
    elif head == "statements":
        name, leaf = "statements", {"answer": "correct"}.get(leaf, leaf)
    elif head == "slots":
        name = {"ordering": "steps", "matching": "targets"}.get(kind, "targets")
        leaf = {"answer": "correct"}.get(leaf, leaf) if kind == "matching" else ""
        if kind == "ordering":
            leaf = ""
    elif head == "items":
        name = "steps" if kind == "ordering" else "items"
    elif head == "templateMode":
        name = "layout"
    else:
        name = head
    if head == "answers":
        index = leaf = ""
    text = name + index + (f".{leaf}" if leaf else "")
    return f"{prefix}.{text}" if prefix else text

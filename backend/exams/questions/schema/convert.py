"""Question format v2 <-> the internal question (type, stem, explanation, answer_text, payload)."""

import hashlib
import random
import re

from exams.questions.schema.fields import DEFAULT_COLUMNS, INTERNAL_TYPE, choice_labels
from exams.store.records import full_payload

STEP_LABEL = re.compile(r"^(step\s*)?\d+[:.]?$", re.I)


def blank(value):
    return value is None or value == "" or value == []


def pool_of(steps, distractors, text):
    """The items of an ordering question in a fixed shuffled order, so the file's order does not give
    the answer away.
    """
    items = steps + distractors
    shuffled = items[:]
    random.Random(hashlib.sha1((text + "|".join(items)).encode()).hexdigest()).shuffle(shuffled)
    if shuffled == items and len(items) > 1:
        shuffled = shuffled[1:] + shuffled[:1]
    return shuffled


def layout_of(question):
    """(layout, template): the template only when the layout is code or prose."""
    template = question.get("template") or ""
    layout = question.get("layout") or ("prose" if template.strip() else "rows")
    return layout, (template if layout != "rows" else "")


def to_internal(question):
    """The internal content of a v2 question, whose shape was checked."""
    kind = question["type"]
    payload = {}
    answer_text = ""
    if kind == "choice":
        choices = question.get("choices") or []
        labels = choice_labels(len(choices))
        payload = {
            "choices": [{"label": label, "text": choice.get("text")} for label, choice in zip(labels, choices)],
            "answers": [label for label, choice in zip(labels, choices) if choice.get("correct")],
        }
    elif kind == "dropdown":
        layout, template = layout_of(question)
        blanks = question.get("blanks") or []
        payload = {
            "blanks": [
                {
                    "id": item.get("id") or f"blank{position}",
                    "label": item.get("label") or "",
                    "options": item.get("options"),
                    "answer": item.get("correct"),
                }
                for position, item in enumerate(blanks, 1)
            ],
            "template": template,
            "templateMode": layout if template else "",
        }
    elif kind == "matching":
        layout, template = layout_of(question)
        targets = question.get("targets") or []
        payload = {
            "items": question.get("items"),
            "slots": [
                {
                    "id": item.get("id") or f"slot{position}",
                    "label": item.get("label") or "",
                    "answer": item.get("correct"),
                }
                for position, item in enumerate(targets, 1)
            ],
            "reuse": bool(question.get("reuse")),
            "template": template,
            "templateMode": layout if template else "",
        }
    elif kind == "ordering":
        steps, distractors = list(question.get("steps") or []), list(question.get("distractors") or [])
        payload = {
            "items": pool_of(steps, distractors, question.get("text") or ""),
            "slots": [
                {"id": f"slot{position}", "label": f"Step {position}", "answer": step}
                for position, step in enumerate(steps, 1)
            ],
            "reuse": False,
        }
    elif kind == "statements":
        payload = {
            "columns": list(question.get("columns") or DEFAULT_COLUMNS),
            "statements": [
                {"text": item.get("text"), "answer": item.get("correct")} for item in question.get("statements") or []
            ],
        }
    elif kind == "reveal":
        answer_text = question.get("answer") or ""
    return {
        "type": INTERNAL_TYPE[kind],
        "stem": question.get("text"),
        "explanation": question.get("explanation") or "",
        "answer_text": answer_text,
        "payload": payload,
    }


def is_ordering(payload):
    """A drag and drop whose targets are positions (Step 1, 2, ...), each item used at most once and no template."""
    slots = payload["slots"]
    answers = [slot.get("answer") for slot in slots]
    return (
        bool(slots)
        and not payload["template"].strip()
        and not payload["reuse"]
        and all(STEP_LABEL.match((slot.get("label") or "").strip()) for slot in slots)
        and len(set(answers)) == len(answers)
    )


def ordered_slots(payload):
    return sorted(payload["slots"], key=lambda slot: slot.get("index", 0))


def from_internal(type_, stem, explanation, answer_text, payload):
    """The v2 question for an internal question's content (only the fields that carry something)."""
    payload = full_payload(payload or {})
    question = {"type": None, "text": stem}
    if type_ == "multiple_choice":
        question["type"] = "choice"
        question["choices"] = [
            {"text": choice["text"], **({"correct": True} if choice["label"] in payload["answers"] else {})}
            for choice in payload["choices"]
        ]
    elif type_ == "dropdown":
        question["type"] = "dropdown"
        has_template = bool(payload["template"].strip())
        if has_template:
            question["layout"], question["template"] = payload["templateMode"] or "prose", payload["template"]
        question["blanks"] = [
            {
                **({"id": item["id"]} if has_template else {}),
                **({"label": item["label"]} if item.get("label") else {}),
                "options": item["options"],
                "correct": item["answer"],
            }
            for item in payload["blanks"]
        ]
    elif type_ == "drag_drop" and is_ordering(payload):
        question["type"] = "ordering"
        ordered = ordered_slots(payload)
        steps = [slot["answer"] for slot in ordered]
        spare = list(payload["items"])
        for step in steps:
            if step in spare:
                spare.remove(step)
        question["steps"] = steps
        if spare:
            question["distractors"] = spare
    elif type_ == "drag_drop":
        question["type"] = "matching"
        has_template = bool(payload["template"].strip())
        question["items"] = list(payload["items"])
        if payload["reuse"]:
            question["reuse"] = True
        if has_template:
            question["layout"], question["template"] = payload["templateMode"] or "prose", payload["template"]
        question["targets"] = [
            {
                **({"id": slot["id"]} if has_template else {}),
                **({"label": slot["label"]} if slot.get("label") else {}),
                "correct": slot["answer"],
            }
            for slot in ordered_slots(payload)
        ]
    elif type_ == "statements":
        question["type"] = "statements"
        if list(payload["columns"]) != DEFAULT_COLUMNS and payload["columns"]:
            question["columns"] = list(payload["columns"])
        question["statements"] = [{"text": item["text"], "correct": item["answer"]} for item in payload["statements"]]
    else:
        question["type"] = "reveal"
        question["answer"] = answer_text or ""
    if explanation:
        question["explanation"] = explanation
    return question

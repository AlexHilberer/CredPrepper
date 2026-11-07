"""A question as an assistant gets it: clean text for every part, pictures listed, and never the answer
or the explanation.
"""

import re

from exams.core.text import plain_text
from exams.questions.schema.convert import is_ordering
from exams.store.records import full_payload

MAX_CONTEXT_CHARS = 4000
PLACEHOLDER = re.compile(r"\{\{(\w+)\}\}")

HOW_TO_ANSWER = {
    "multiple_choice_single": "Give the letter of the one correct choice.",
    "multiple_choice_multiple": "Give the letters of all correct choices.",
    "dropdown": "Give the chosen option for every blank.",
    "drag_drop": "Give the item that belongs to every target.",
    "ordering": "Give the item for every step, in order.",
    "statements": "Give one value from the columns for every statement.",
}


def text_of(markdown, pictures):
    text, found = plain_text(markdown)
    pictures.extend(found)
    return text


def with_blank_markers(template):
    return PLACEHOLDER.sub(lambda match: f"[blank {match.group(1)}]", template or "")


def context_of(panel, pictures):
    if panel is None:
        return None
    text = text_of(panel.markdown or panel.html, pictures)
    return {
        "kind": panel.kind,
        "title": panel.title,
        "text": text if len(text) <= MAX_CONTEXT_CHARS else text[:MAX_CONTEXT_CHARS].rsplit(" ", 1)[0] + " …",
    }


def parts_of(question, payload, pictures):
    """The type specific part of the presentation."""
    if question.type == "multiple_choice":
        kind = "multiple" if len(payload["answers"]) > 1 else "single"
        return {
            "answer_kind": f"multiple_choice_{kind}",
            "choices": [
                {"letter": choice["label"], "text": text_of(choice["text"], pictures)} for choice in payload["choices"]
            ],
            "selection": kind,
        }
    if question.type == "dropdown":
        blanks = [
            {
                "id": blank["id"],
                "label": text_of(blank.get("label") or "", pictures),
                "options": [text_of(option, pictures) for option in blank["options"]],
            }
            for blank in payload["blanks"]
        ]
        return {
            "answer_kind": "dropdown",
            "blanks": blanks,
            "template": text_of(with_blank_markers(payload["template"]), pictures) or None,
        }
    if question.type == "drag_drop":
        kind = "ordering" if is_ordering(payload) else "drag_drop"
        slots = [{"id": slot["id"], "label": text_of(slot.get("label") or "", pictures)} for slot in payload["slots"]]
        return {
            "answer_kind": kind,
            "items": [text_of(item, pictures) for item in payload["items"]],
            "targets": slots,
            "template": text_of(with_blank_markers(payload["template"]), pictures) or None,
            "items_can_repeat": bool(payload["reuse"]),
        }
    return {
        "answer_kind": "statements",
        "columns": payload["columns"] or ["Yes", "No"],
        "statements": [
            {"number": number, "text": text_of(item["text"], pictures)}
            for number, item in enumerate(payload["statements"], 1)
        ],
    }


def present(question, exam, panel, token):
    """The question for an assistant: `token` is what `check_answer` needs to grade it."""
    payload = full_payload(question.payload)
    pictures = []
    area = next((area["name"] for area in exam.areas if area["id"] == question.area_id), None)
    shown = {
        "question_token": token,
        "exam": exam.code,
        "number": question.number,
        "area": area,
        "context": context_of(panel, pictures),
        "prompt": text_of(question.stem, pictures),
    }
    shown.update(parts_of(question, payload, pictures))
    shown["how_to_answer"] = HOW_TO_ANSWER[shown["answer_kind"]]
    shown["pictures"] = pictures
    return shown

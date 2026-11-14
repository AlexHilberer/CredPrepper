"""A question reduced to what matters (ids, labels and pool order ignored), to check that a conversion lost nothing."""

import re

from exams.questions.schema.convert import is_ordering
from exams.store.records import full_payload

PLACEHOLDER = re.compile(r"\{\{([^{}]+)\}\}")


def numbered(template, ids):
    """The template with each placeholder replaced by its position, so ids may differ."""
    position = {identifier: index for index, identifier in enumerate(ids)}
    return PLACEHOLDER.sub(lambda match: "{{%s}}" % position.get(match.group(1), match.group(1)), template or "")


def canonical(type_, stem, explanation, answer_text, payload):
    payload = full_payload(payload or {})
    head = (stem.strip(), (explanation or "").strip())
    if type_ == "multiple_choice":
        return (
            "choice",
            *head,
            tuple(choice["text"] for choice in payload["choices"]),
            tuple(sorted(choice["text"] for choice in payload["choices"] if choice["label"] in payload["answers"])),
        )
    if type_ == "dropdown":
        ids = [blank["id"] for blank in payload["blanks"]]
        template = payload["template"] if payload["template"].strip() else ""
        return (
            "dropdown",
            *head,
            tuple((blank.get("label") or "", tuple(blank["options"]), blank["answer"]) for blank in payload["blanks"]),
            numbered(template, ids),
            payload["templateMode"] if template else "",
        )
    if type_ == "drag_drop":
        slots = sorted(payload["slots"], key=lambda slot: slot.get("index", 0))
        if is_ordering(payload):
            return ("ordering", *head, tuple(slot["answer"] for slot in slots), tuple(sorted(payload["items"])))
        template = payload["template"] if payload["template"].strip() else ""
        return (
            "matching",
            *head,
            tuple(sorted(payload["items"])),
            tuple((slot.get("label") or "", slot["answer"]) for slot in slots),
            bool(payload["reuse"]),
            numbered(template, [slot["id"] for slot in slots]),
            payload["templateMode"] if template else "",
        )
    if type_ == "statements":
        return (
            "statements",
            *head,
            tuple(payload["columns"] or ["Yes", "No"]),
            tuple((item["text"], item["answer"]) for item in payload["statements"]),
        )
    return ("reveal", *head, (answer_text or "").strip())

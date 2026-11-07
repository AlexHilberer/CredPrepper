"""Checks an answer passed on by an assistant against the question's correct answers, whatever shape it comes in."""

import re

from exams.core.text import plain_text
from exams.store.records import full_payload

WRAPPERS = ("choices", "answers", "blanks", "targets", "slots", "statements")
LIST_SPLIT = re.compile(r"\s*(?:,|;|\band\b|\s)\s*", re.I)


def norm(value):
    return " ".join(plain_text(str(value if value is not None else ""))[0].casefold().split())


def unwrap(answer):
    if isinstance(answer, dict) and len(answer) == 1 and next(iter(answer)) in WRAPPERS:
        return next(iter(answer.values()))
    return answer


def given_for(parts, answer):
    """One given value (or None) for each part `{id, label}`: from a mapping by id, label or 1-based
    number, or from a list in order.
    """
    answer = unwrap(answer)
    if isinstance(answer, (list, tuple)):
        return [answer[index] if index < len(answer) else None for index in range(len(parts))]
    if not isinstance(answer, dict):
        return [None] * len(parts)
    by_name = {norm(key): value for key, value in answer.items()}
    found = []
    for number, part in enumerate(parts, 1):
        value = answer.get(part["id"], by_name.get(norm(part["id"])))
        if value is None and part["label"]:
            value = by_name.get(norm(part["label"]))
        found.append(by_name.get(str(number)) if value is None else value)
    return found


def split_answer(text, choices):
    """A spoken answer as a list: the whole text when it is a choice's text, 'AB' as two letters, else
    split at commas and 'and'.
    """
    text = text.strip()
    if norm(text) in {norm(choice["text"]) for choice in choices}:
        return [text]
    labels = {choice["label"].casefold() for choice in choices}
    if 1 < len(text) <= 6 and all(char.casefold() in labels for char in text):
        return list(text)
    return [part for part in LIST_SPLIT.split(text) if part] if len(text) <= 12 else [text]


def letters_given(answer, choices):
    """The set of choice letters an answer names: letters as such, or the text of a choice."""
    answer = unwrap(answer)
    if isinstance(answer, str):
        answer = split_answer(answer, choices)
    if not isinstance(answer, (list, tuple)):
        return set()
    texts = {norm(choice["text"]): choice["label"] for choice in choices}
    labels = {choice["label"].casefold(): choice["label"] for choice in choices}
    return {labels.get(str(item).strip().casefold()) or texts.get(norm(item)) or f"?{item}" for item in answer}


def grade_choice(question, answer):
    payload = full_payload(question.payload)
    expected = set(payload["answers"])
    given = letters_given(answer, payload["choices"])
    correct_choices = [
        {"letter": choice["label"], "text": plain_text(choice["text"])[0]}
        for choice in payload["choices"]
        if choice["label"] in expected
    ]
    is_right = given == expected
    return {
        "correct": int(is_right),
        "total": 1,
        "correct_choices": correct_choices,
        "given": sorted(given) if given else [],
    }


def part_result(part, given, expected):
    shown = plain_text(str(expected))[0]
    return {
        "part": part["label"] or part["id"],
        "given": None if given is None else str(given),
        "expected": shown,
        "ok": given is not None and norm(given) == norm(expected),
    }


def grade_parts(question, answer):
    payload = full_payload(question.payload)
    if question.type == "dropdown":
        parts = [
            ({"id": blank["id"], "label": plain_text(blank.get("label") or "")[0]}, blank["answer"])
            for blank in payload["blanks"]
        ]
    elif question.type == "drag_drop":
        parts = [
            ({"id": slot["id"], "label": plain_text(slot.get("label") or "")[0]}, slot["answer"])
            for slot in payload["slots"]
        ]
    else:
        parts = [
            ({"id": str(number), "label": plain_text(item["text"])[0]}, item["answer"])
            for number, item in enumerate(payload["statements"], 1)
        ]
    given = given_for([part for part, _ in parts], answer)
    results = [part_result(part, value, expected) for (part, expected), value in zip(parts, given)]
    return {"correct": sum(result["ok"] for result in results), "total": len(results), "parts": results}


def grade(question, answer):
    """{correct, total, ...details} of an answer; a question of the reveal-only kind cannot be graded."""
    if question.type == "answer_reveal":
        raise ValueError("A reveal-only question cannot be graded.")
    return grade_choice(question, answer) if question.type == "multiple_choice" else grade_parts(question, answer)

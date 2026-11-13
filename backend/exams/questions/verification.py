"""Prepares what the verifier agent is asked and stores what it answers (a pilot: nothing about the question changes)."""

import json

from exams.ai import embeddings, image_text
from exams.core.images import CONTENT_TYPES
from exams.store import checks, files, questions
from exams.store.clients import queue
from exams.store.records import QuestionCheck, now_iso

QUEUE = "verify-requests"
SOURCES = {"microsoft": "Microsoft Learn"}  # provider slug -> the documentation source its exams are checked against
VERDICTS = (
    "ok",
    "outdated",
    "answer_differs",
    "ambiguous",
    "inconclusive",
    "failed",
)  # failed: the agent could not run
MAX_SOURCES = 6
MAX_TEXT = 4000
MAX_PICTURES = 4
MAX_PICTURE_BYTES = 4_000_000


def request_text(exam, question):
    """The JSON text the agent receives for one question."""
    return json.dumps(
        {
            "exam": exam.code,
            "title": exam.title,
            "provider": exam.provider,
            "number": question.number,
            "type": question.type,
            "stem": question.stem,
            "payload": question.payload,
            "stored_answer": question.answer_text,
            "stored_explanation": question.explanation,
        },
        ensure_ascii=False,
    )


def pictures(question):
    """[(bytes, media type)] of the question's pictures in order, so the model sees its exhibits; a missing
    or huge picture is left out and there are at most a few.
    """
    found = []
    for link in image_text.links_of(question):
        container, name = image_text.location(link)
        data = files.get(container, name)
        media = CONTENT_TYPES.get(name.rsplit(".", 1)[-1].lower())
        if data and media and len(data) <= MAX_PICTURE_BYTES:
            found.append((data, media))
        if len(found) == MAX_PICTURES:
            break
    return found


def normalize(raw):
    """A verdict the agent returned, made safe to store: a known verdict (it needs a source to say more than
    inconclusive), at most a few sources and a confidence between 0 and 1.
    """
    sources = [
        {key: str(item.get(key, ""))[:MAX_TEXT] for key in ("url", "title", "quote")}
        for item in (raw.get("sources") or [])
        if isinstance(item, dict) and item.get("url")
    ][:MAX_SOURCES]
    verdict = raw.get("verdict") if raw.get("verdict") in VERDICTS else "inconclusive"
    if not sources and verdict not in ("ok", "failed"):
        verdict = "inconclusive"
    try:
        confidence = min(max(float(raw.get("confidence", 0)), 0.0), 1.0)
    except (TypeError, ValueError):
        confidence = 0.0
    return {
        "verdict": verdict,
        "proposed_answer": str(raw.get("proposed_answer") or "")[:MAX_TEXT],
        "explanation": str(raw.get("explanation") or "")[:MAX_TEXT],
        "sources": sources,
        "confidence": confidence,
    }


def save_result(question, raw, run_id, model, seconds):
    record = QuestionCheck(
        exam=question.exam,
        number=question.number,
        model=model,
        run_id=run_id,
        seconds=round(float(seconds), 2),
        text_hash=embeddings.digest_of(question),
        checked_at=now_iso(),
        **normalize(raw),
    )
    checks.save_check(record)
    return record


def pending(exam_slug, limit=0):
    """Numbers of the live questions that have no current check (a failed one does not count), in order."""
    done = {check.number: check.text_hash for check in checks.list_checks(exam_slug) if check.verdict != "failed"}
    found = []
    rows = [row for row in questions.scan(exam_slug) if not row["retired"]]
    for start in range(0, len(rows), 40):
        for question in questions.fetch((exam_slug, row["number"]) for row in rows[start : start + 40]).values():
            if done.get(question.number) != embeddings.digest_of(question):
                found.append(question.number)
    found.sort()
    return found[:limit] if limit else found


def checkable(exam):
    return exam.provider in SOURCES


def enqueue(exam_slug, numbers):
    queue(QUEUE).send_message(json.dumps({"exam": exam_slug, "numbers": list(numbers)}))


def check_data(check, question=None):
    """A stored check for the API; with the question, `stale` says it changed since it was checked."""
    data = {
        "verdict": check.verdict,
        "proposed_answer": check.proposed_answer,
        "explanation": check.explanation,
        "sources": check.sources,
        "confidence": check.confidence,
        "checked_at": check.checked_at,
        "model": check.model,
    }
    if question is not None:
        data["stale"] = check.text_hash != embeddings.digest_of(question)
    return data

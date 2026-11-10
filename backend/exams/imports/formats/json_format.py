"""Translates an uploaded JSON document (format v2, certprepper-import/v1 or the legacy bank layout)
into editor submissions.
"""

from rest_framework.exceptions import ValidationError

from exams.imports.formats import json_v2
from exams.imports.jobs.candidate import AreasOnly, Candidate
from exams.questions.question_validation import validate_submission
from exams.questions.schema import FORMAT as FORMAT_V2
from exams.store.records import QUESTION_TYPES

FORMAT = "certprepper-import/v1"
PAYLOAD_KEYS = (
    "choices",
    "answers",
    "blanks",
    "statements",
    "columns",
    "slots",
    "items",
    "template",
    "templateMode",
    "reuse",
)


def short_notes(notes):
    """Reviewer notes from the file: up to 10 short texts."""
    return (
        [note.strip()[:300] for note in notes if isinstance(note, str) and note.strip()][:10]
        if isinstance(notes, list)
        else []
    )


def https_only(url):
    return url if isinstance(url, str) and url.startswith("https://") and len(url) <= 500 else ""


def is_v2(document):
    return isinstance(document, dict) and document.get("format") == FORMAT_V2


def read_document(document):
    """Split a decoded document into (meta, panels by key, area names, raw questions); raises
    ValidationError for a document that cannot be read at all.
    """
    if not isinstance(document, dict):
        raise ValidationError({"document": "The file must contain a JSON object."})
    fmt = document.get("format")
    if fmt not in (None, FORMAT, FORMAT_V2):
        raise ValidationError({"format": f"Unknown format {fmt!r}; use {FORMAT_V2!r}."})
    raw = document.get("questions")
    if not isinstance(raw, list) or not raw:
        raise ValidationError({"questions": "Add a non-empty list of questions."})
    exam = document.get("exam") if isinstance(document.get("exam"), dict) else {}
    meta = {
        "provider": document.get("provider") or document.get("provider_name") or "",
        "code": exam.get("code") or document.get("exam_code") or "",
        "title": exam.get("title") or document.get("exam_title") or "",
        "official_url": exam.get("official_url") or "",
        "level": exam.get("level") or "",
        "description": exam.get("description") or "",
        "retired": exam.get("retired") is True,
    }
    if is_v2(document):
        panels, areas = json_v2.read_v2(document)
        return meta, panels, areas, raw
    panels = {}
    for panel in document.get("panels") or []:
        if isinstance(panel, dict) and isinstance(panel.get("id"), str):
            panels[panel["id"]] = {
                "kind": panel.get("kind"),
                "title": panel.get("title"),
                "markdown": panel.get("markdown"),
            }
    areas = [name for name in document.get("areas") or [] if isinstance(name, str) and name.strip()]
    return meta, panels, areas, raw


def with_ids(payload):
    """Fill what a scraper may leave out: choice labels A, B, C.. (as the validator assigns them),
    blank1.. for dropdowns and slot1.. for drag and drop.
    """
    choices = payload.get("choices")
    if isinstance(choices, list):
        payload["choices"] = [
            {**choice, "label": chr(ord("A") + position)} if isinstance(choice, dict) else choice
            for position, choice in enumerate(choices)
        ]
    for key, prefix in (("blanks", "blank"), ("slots", "slot")):
        entries = payload.get(key)
        if isinstance(entries, list):
            payload[key] = [
                {**entry, "id": entry.get("id") or f"{prefix}{position}"} if isinstance(entry, dict) else entry
                for position, entry in enumerate(entries, 1)
            ]
    return payload


def submission_of(raw, areas, panels):
    """(data for validate_submission, panel key, area name) for one raw question."""
    payload = (
        raw.get("payload")
        if isinstance(raw.get("payload"), dict)
        else {key: raw[key] for key in PAYLOAD_KEYS if key in raw}
    )
    name = raw.get("area") or raw.get("topic") or ""
    area_name = name.strip() if isinstance(name, str) else ""
    area = next((candidate for candidate in areas if candidate["name"].casefold() == area_name.casefold()), None)
    panel_key = raw.get("panel")
    data = {
        "type": raw.get("type"),
        "stem": raw.get("stem") if "stem" in raw else raw.get("stemRaw"),
        "explanation": raw.get("explanation"),
        "answer_text": raw.get("answer_text") if "answer_text" in raw else raw.get("answerText"),
        "area_id": area["id"] if area else None,
        "payload": with_ids(dict(payload)),
    }
    if panel_key in panels:
        data["new_panel"] = panels[panel_key]
    return data, panel_key, area_name


def translate(raw_questions, areas, panels, v2=False):
    """One Candidate per raw question, validated with the editor's rules; problems are listed by field
    path, never raised.
    """
    candidates = []
    for index, raw in enumerate(raw_questions):
        if v2:
            candidates.append(json_v2.translate_question(index, raw, areas, panels, short_notes, https_only))
            continue
        if not isinstance(raw, dict):
            candidate = Candidate(index, {}, None, "", False, "")
            candidate.errors = {"question": "Must be an object."}
            candidates.append(candidate)
            continue
        data, panel_key, area_name = submission_of(raw, areas, panels)
        candidate = Candidate(
            index,
            data,
            panel_key,
            area_name,
            bool(raw.get("retired")),
            https_only(raw.get("source_url")),
            short_notes(raw.get("issues")),
        )
        problems = {}
        if panel_key is not None and panel_key not in panels:
            problems["panel"] = f"Unknown panel {panel_key!r}; define it under panels."
        if data["type"] not in QUESTION_TYPES:
            problems["type"] = f"Choose one of {list(QUESTION_TYPES)}."
        if data["area_id"] is None:
            problems["area_id"] = (
                f"Unknown area {area_name!r}; use one of the exam's areas." if area_name else "Set the area."
            )
        try:
            candidate.cleaned = validate_submission(AreasOnly(areas), [], data)
        except ValidationError as error:
            problems = {**error.detail, **problems} if isinstance(error.detail, dict) else problems
        candidate.errors = {path: str(message) for path, message in problems.items()}
        if candidate.errors:
            candidate.cleaned = None
        candidates.append(candidate)
    return candidates

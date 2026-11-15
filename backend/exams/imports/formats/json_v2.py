"""Questions of the public format v2 (backend/exams/questions/schema/README.md) as import candidates."""

from exams.imports.jobs.candidate import Candidate, find_area, read_areas, read_panels, validated
from exams.questions.schema import INTERNAL_TYPE, check_question, to_internal, v2_path


def read_v2(document):
    """(panels by id, area names) of a v2 document."""
    panels = read_panels(document.get("case_studies"), kind="kind", title="title", markdown="text", html="html")
    return panels, read_areas(document)


def placeholder(raw):
    """What is shown for a question whose shape is too broken to convert."""
    text = raw.get("text") if isinstance(raw, dict) and isinstance(raw.get("text"), str) else ""
    return {
        "type": INTERNAL_TYPE.get(raw.get("type")) if isinstance(raw, dict) else None,
        "stem": text,
        "explanation": "",
        "answer_text": "",
        "area_id": 0,
        "payload": {},
    }


def translate_question(index, raw, areas, panels, short_notes, https_only):
    """The Candidate of one v2 question; every problem is listed under the path in the file."""
    shape = check_question(raw)
    if shape:
        candidate = Candidate(index, placeholder(raw), None, "", False, "")
        candidate.errors = shape
        return candidate
    name = (raw.get("area") or "").strip()
    area = find_area(areas, name)
    case_study = raw.get("case_study") or None
    data = {**to_internal(raw), "area_id": area["id"] if area else None}
    if case_study in panels:
        data["new_panel"] = panels[case_study]
    candidate = Candidate(
        index,
        data,
        case_study,
        name,
        bool(raw.get("retired")),
        https_only(raw.get("source_url")),
        short_notes(raw.get("notes")),
        raw.get("source_number") or 0,
    )
    problems = {}
    if case_study is not None and case_study not in panels:
        problems["case_study"] = f"Unknown case study {case_study!r}; define it under case_studies."
    if area is None:
        problems["area"] = f"Unknown area {name!r}; use one of the exam's areas." if name else "Set the area."
    for path, message in validated(data, areas)[1].items():
        problems.setdefault(v2_path(raw["type"], path), str(message))
    candidate.errors = problems
    return candidate

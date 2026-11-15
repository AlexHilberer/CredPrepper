"""A candidate in the shape the question card renders (answers shown), or the raw draft while it is invalid."""

from rest_framework.exceptions import ValidationError

from exams.imports.jobs.areas import merged_areas
from exams.imports.jobs.candidate import AreasOnly
from exams.questions.question_validation import validate_submission
from exams.store.records import full_payload


def areas_of(job, exam):
    if exam:
        return (
            merged_areas(exam.areas, job.replace_areas) if job.mode == "replace" and job.replace_areas else exam.areas
        )
    return [{"id": position, "name": name} for position, name in enumerate(job.new_exam.get("areas", []), 1)]


def clean(job, exam, data):
    """The editor's validation of a draft against the exam's areas (or the proposed ones); raises ValidationError."""
    return validate_submission(AreasOnly(areas_of(job, exam)), [], data)


def preview_of(job, exam, item):
    area = next((area for area in areas_of(job, exam) if area["id"] == item.data.get("area_id")), None)
    try:
        cleaned = clean(job, exam, item.data)
    except ValidationError:
        return {
            "type": item.data.get("type"),
            "stem": item.data.get("stem") or "",
            "explanation": item.data.get("explanation") or "",
            "answer_text": item.data.get("answer_text") or "",
            "payload": full_payload(item.data.get("payload") or {}),
            "panel": item.data.get("new_panel"),
            "area": area["name"] if area else item.area_name or None,
        }
    return {
        "type": cleaned["type"],
        "stem": cleaned["stem"],
        "explanation": cleaned["explanation"],
        "answer_text": cleaned["answer_text"],
        "payload": full_payload(cleaned["payload"]),
        "panel": cleaned["new_panel"],
        "area": area["name"] if area else None,
    }

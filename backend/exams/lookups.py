from rest_framework.exceptions import NotFound

from .inputs import parse_int
from .problems import problems_of
from .serializers import question_data
from .store import catalog, panels as panel_store, questions


def load_exam(slug):
    exam = catalog.get_exam(slug)
    if exam is None:
        raise NotFound("Exam not found.")
    return exam


def parse_id(question_id):
    exam_slug, _, text = question_id.rpartition(".")
    number = parse_int(text)
    if not exam_slug or number is None:
        raise NotFound("Question not found.")
    return exam_slug, number


def load_question(question_id, request=None):
    """(question, exam); with `request`, an `If-Match` header says which version the person saw, and a
    save of a newer one is refused.
    """
    exam_slug, number = parse_id(question_id)
    question = questions.get_question(exam_slug, number)
    exam = catalog.get_exam(exam_slug)
    if question is None or exam is None or question.deleted_at:
        raise NotFound("Question not found.")
    if request is not None and request.headers.get("If-Match"):
        question.version = request.headers["If-Match"]
    return question, exam


def panels_for(listed):
    """{exam slug: {panel id: Panel}} for the panels these questions use (only those are read)."""
    wanted = {}
    for question in listed:
        if question.panel_id:
            wanted.setdefault(question.exam, set()).add(question.panel_id)
    return {slug: panel_store.get_panels(slug, ids) for slug, ids in wanted.items()}


def panels_of(exam_slug, listed):
    return panels_for(listed).get(exam_slug, {})


def question_cards(page_rows, exams, permissions):
    """The full questions behind one page of light rows, with their exam and open problems."""
    full = questions.fetch((row["exam"], row["number"]) for row in page_rows)
    panels = panels_for(full.values())
    return [
        {
            **question_data(
                full[(row["exam"], row["number"])], exams[row["exam"]], panels.get(row["exam"], {}), permissions
            ),
            "exam_slug": row["exam"],
            "exam_code": exams[row["exam"]].code,
            "provider_slug": exams[row["exam"]].provider,
            "problems": problems_of(row),
        }
        for row in page_rows
        if (row["exam"], row["number"]) in full
    ]

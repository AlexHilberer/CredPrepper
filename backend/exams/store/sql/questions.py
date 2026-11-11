from django.db import IntegrityError, transaction
from django.db.models import F, Max, Q

from exams.core.errors import QuestionChanged
from exams.store import models
from exams.store.records import Question
from exams.store.table.questions import (  # noqa: F401  (backend-neutral helpers shared with the Table store)
    LIGHT_COLUMNS,
    RETIRED_MODES,
    UPLOAD_LINK,
    QuestionNumberTaken,
    counts_of,
    row_key,
    uploaded_images,
)

CONTENT_FIELDS = [
    "type",
    "status",
    "stem",
    "explanation",
    "answer_text",
    "payload",
    "flags",
    "panel_id",
    "panel_kind",
    "area_id",
    "accepted",
    "deleted_at",
    "deleted_by",
    "retired",
    "retired_by",
    "retired_at",
    "retired_reason",
    "created_by",
    "created_at",
    "updated_by",
    "updated_at",
    "verified_by",
    "verified_at",
    "source_pages",
    "source_file",
]
FETCH_SIZE = 40
BATCH = 500


def question_of(row):
    question = Question(exam=row.exam, number=row.number, **{name: getattr(row, name) for name in CONTENT_FIELDS})
    question.version = str(row.version)
    return question


def values_of(question):
    return {name: getattr(question, name) for name in CONTENT_FIELDS}


def create_question(question):
    try:
        with transaction.atomic():
            row = models.Question.objects.create(exam=question.exam, number=question.number, **values_of(question))
    except IntegrityError as error:
        raise QuestionNumberTaken(f"{question.exam} already has question {question.number}") from error
    question.version = str(row.version)


def save_question(question):
    """Write the question; one that was read from the store (it has a `version`) is only written if nobody
    saved it since, else QuestionChanged.
    """
    version = getattr(question, "version", "")
    rows = models.Question.objects.filter(exam=question.exam, number=question.number)
    if version:
        changed = rows.filter(version=int(version)).update(**values_of(question), version=F("version") + 1)
        if not changed:
            raise QuestionChanged(f"{question.exam}.{question.number} was changed by someone else")
    else:
        rows.get_or_create(defaults=values_of(question), exam=question.exam, number=question.number)
        rows.update(**values_of(question), version=F("version") + 1)
    question.version = str(rows.values_list("version", flat=True).get())


def save_questions(questions):
    """Upsert many questions of one exam in batches."""
    questions = list(questions)
    for start in range(0, len(questions), BATCH):
        group = questions[start : start + BATCH]
        by_exam = {}
        for question in group:
            by_exam.setdefault(question.exam, []).append(question)
        with transaction.atomic():
            for exam, items in by_exam.items():
                existing = {
                    row.number: row
                    for row in models.Question.objects.filter(exam=exam, number__in=[q.number for q in items])
                }
                updates, creates = [], []
                for question in items:
                    row = existing.get(question.number)
                    if row is None:
                        creates.append(models.Question(exam=exam, number=question.number, **values_of(question)))
                        continue
                    for name, value in values_of(question).items():
                        setattr(row, name, value)
                    row.version += 1
                    updates.append(row)
                models.Question.objects.bulk_create(creates)
                models.Question.objects.bulk_update(updates, [*CONTENT_FIELDS, "version"])


def delete_question(exam_slug, number):
    models.Question.objects.filter(exam=exam_slug, number=number).delete()


def delete_questions(exam_slug, numbers=None):
    rows = models.Question.objects.filter(exam=exam_slug)
    if numbers is not None:
        rows = rows.filter(number__in=list(numbers))
    rows.delete()


def light_query(rows, include_deleted, retired):
    if not include_deleted:
        rows = rows.filter(deleted_at="")
        if retired != "show":
            rows = rows.filter(retired=(retired == "only"))
    return list(rows.order_by("exam", "number").values("exam", *LIGHT_COLUMNS))


def scan(
    exam_slug=None,
    include_deleted=False,
    retired="hide",
    *,
    status=None,
    created_by_set=False,
    verified_at_set=False,
    deleted_only=False,
    area_unset_or_type=None,
):
    """Light rows (no content) of an exam or of every exam, ordered by exam and number; see the Table store."""
    rows = models.Question.objects.all()
    if exam_slug:
        rows = rows.filter(exam=exam_slug)
    if status is not None:
        rows = rows.filter(status=status)
    if created_by_set:
        rows = rows.exclude(created_by="")
    if verified_at_set:
        rows = rows.exclude(verified_at="")
    if deleted_only:
        rows = rows.exclude(deleted_at="")
        include_deleted = True
    if area_unset_or_type is not None:
        rows = rows.filter(Q(area_id=0) | Q(type=area_unset_or_type))
    return light_query(rows, include_deleted, retired)


def fetch(refs):
    found = {}
    refs = list(refs)
    for start in range(0, len(refs), FETCH_SIZE):
        wanted = Q()
        for exam, number in refs[start : start + FETCH_SIZE]:
            wanted |= Q(exam=exam, number=number)
        for row in models.Question.objects.filter(wanted):
            found[(row.exam, row.number)] = question_of(row)
    return found


def light_rows(exam_slug, numbers):
    """Light rows (deleted ones too) of just these questions of an exam, read without the documents."""
    rows = models.Question.objects.filter(exam=exam_slug, number__in=sorted(set(numbers)))
    return light_query(rows, True, "show")


def get_question(exam_slug, number):
    row = models.Question.objects.filter(exam=exam_slug, number=number).first()
    return question_of(row) if row else None


def next_number(exam_slug):
    return (models.Question.objects.filter(exam=exam_slug).aggregate(top=Max("number"))["top"] or 0) + 1


def uploaded_images_of_exam(exam_slug, except_number=None):
    """Uploaded images used by the exam's questions (deleted ones too), optionally leaving one question out."""
    names = set()
    for row in models.Question.objects.filter(exam=exam_slug).exclude(number=except_number or -1):
        names |= uploaded_images(question_of(row))
    return names

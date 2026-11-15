from rest_framework.exceptions import NotFound, ValidationError

from exams.ai import embeddings
from exams.core.inputs import parse_int
from exams.store import catalog, files, flags, lifecycle, progress, questions

KINDS = ("question", "exam", "provider")
LISTED_QUESTIONS = 200


def deleted_questions():
    """The newest deleted questions and how many there are (those of a deleted exam go with the exam)."""
    exams = {exam.slug: exam for exam in catalog.list_exams(include_deleted=True)}
    rows = sorted(
        (
            row
            for row in questions.scan(deleted_only=True)
            if row["exam"] in exams and not exams[row["exam"]].deleted_at
        ),
        key=lambda row: row["deleted_at"],
        reverse=True,
    )
    total, rows = len(rows), rows[:LISTED_QUESTIONS]
    full = questions.fetch((row["exam"], row["number"]) for row in rows)
    listed = [
        {
            "id": f"{row['exam']}.{row['number']}",
            "number": row["number"],
            "type": row["type"],
            "stem": full[(row["exam"], row["number"])].stem if (row["exam"], row["number"]) in full else "",
            "exam_slug": row["exam"],
            "exam_code": exams[row["exam"]].code,
            "provider_slug": exams[row["exam"]].provider,
            "deleted_at": row["deleted_at"],
            "deleted_by": row.get("deleted_by") or "",
        }
        for row in rows
    ]
    return listed, total


def deleted_exams():
    """Exams deleted on their own; the ones that went with a deleted provider come back with it."""
    providers = {provider.slug: provider for provider in catalog.list_providers(include_deleted=True)}
    return [
        {
            "slug": exam.slug,
            "code": exam.code,
            "title": exam.title,
            "provider": exam.provider,
            "question_count": exam.counts["questions"],
            "deleted_at": exam.deleted_at,
        }
        for exam in sorted(catalog.list_exams(include_deleted=True), key=lambda item: item.deleted_at, reverse=True)
        if exam.deleted_at
        and exam.deleted_at != (providers[exam.provider].deleted_at if exam.provider in providers else None)
    ]


def deleted_providers():
    exams = catalog.list_exams(include_deleted=True)
    return [
        {
            "slug": provider.slug,
            "name": provider.name,
            "exam_count": sum(exam.provider == provider.slug for exam in exams),
            "deleted_at": provider.deleted_at,
        }
        for provider in sorted(
            catalog.list_providers(include_deleted=True), key=lambda item: item.deleted_at, reverse=True
        )
        if provider.deleted_at
    ]


def deleted_question(question_id):
    exam_slug, _, text = question_id.rpartition(".")
    number = parse_int(text)
    question = questions.get_question(exam_slug, number) if exam_slug and number is not None else None
    if question is None or not question.deleted_at:
        raise NotFound("No such deleted question.")
    return question


def deleted_exam(slug):
    exam = catalog.get_exam(slug, include_deleted=True)
    if exam is None or not exam.deleted_at:
        raise NotFound("No such deleted exam.")
    return exam


def deleted_provider(slug):
    provider = catalog.get_provider(slug, include_deleted=True)
    if provider is None or not provider.deleted_at:
        raise NotFound("No such deleted provider.")
    return provider


def restore(kind, item_id):
    if kind == "question":
        question = deleted_question(item_id)
        question.deleted_at, question.deleted_by = "", ""
        questions.save_question(question)
        lifecycle.recount(question.exam)
    elif kind == "exam":
        exam = deleted_exam(item_id)
        provider = catalog.get_provider(exam.provider)
        if provider is None:
            raise ValidationError({"id": "Restore the provider first."})
        lifecycle.restore_exam(exam.slug)
        lifecycle.recount(exam.slug)
    else:
        lifecycle.restore_provider(deleted_provider(item_id).slug)
        for exam in catalog.list_exams(provider=item_id):
            lifecycle.recount(exam.slug)


def purge(kind, item_id):
    if kind == "question":
        question = deleted_question(item_id)
        for name in questions.uploaded_images(question) - questions.uploaded_images_of_exam(
            question.exam, except_number=question.number
        ):
            files.delete("uploads", name)
        questions.delete_question(question.exam, question.number)
        embeddings.remove_question(question.exam, question.number)
        progress.forget_question(question.exam, question.number)
        flags.delete_for_question(question.exam, question.number)
        lifecycle.recount(question.exam)
    elif kind == "exam":
        lifecycle.delete_exam(deleted_exam(item_id).slug)
    else:
        lifecycle.delete_provider(deleted_provider(item_id).slug)

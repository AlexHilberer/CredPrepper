from django.db import transaction

from exams.store import models
from exams.store.records import Flag
from exams.store.table.flags import STATUS_OPEN, public_id, split_id  # noqa: F401

FIELDS = (
    "kind",
    "reason",
    "user",
    "username",
    "link",
    "status",
    "created_at",
    "resolved_by",
    "resolved_at",
    "note",
    "retired_question",
    "seen_at",
)


def flag_of(row):
    return Flag(exam=row.exam, number=row.number, id=row.flag_id, **{name: getattr(row, name) for name in FIELDS})


def newest_first(rows):
    return [flag_of(row) for row in rows.order_by("-created_at")]


def save_flag(flag):
    models.Flag.objects.update_or_create(
        exam=flag.exam,
        number=flag.number,
        flag_id=flag.id,
        defaults={name: getattr(flag, name) for name in FIELDS},
    )


def update_flag(flag, change):
    """Change the stored flag in place (`change(flag)`, which may raise to refuse) under a row lock."""
    with transaction.atomic():
        row = models.Flag.objects.select_for_update().get(exam=flag.exam, number=flag.number, flag_id=flag.id)
        stored = flag_of(row)
        change(stored)
        save_flag(stored)
        return stored


def get_flag(exam_slug, public):
    parts = split_id(public)
    if parts is None:
        return None
    row = models.Flag.objects.filter(exam=exam_slug, number=parts[0], flag_id=parts[1]).first()
    return flag_of(row) if row else None


def all_rows():
    """Every flag of every exam, newest first."""
    return newest_first(models.Flag.objects.all())


def list_for_user(user_id, exam_slug=None):
    """The user's own flags, newest first."""
    rows = models.Flag.objects.filter(user=user_id)
    return newest_first(rows.filter(exam=exam_slug) if exam_slug else rows)


def list_open(exam_slug, number=None):
    rows = models.Flag.objects.filter(exam=exam_slug, status=STATUS_OPEN)
    return newest_first(rows.filter(number=number) if number is not None else rows)


def delete_flag(flag):
    models.Flag.objects.filter(exam=flag.exam, number=flag.number, flag_id=flag.id).delete()


def delete_for_question(exam_slug, number):
    models.Flag.objects.filter(exam=exam_slug, number=number).delete()


def delete_for_exam(exam_slug):
    models.Flag.objects.filter(exam=exam_slug).delete()

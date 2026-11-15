"""Helpers the management commands share."""

from django.core.management.base import CommandError

from exams.store import catalog


def exam_slugs(exam=None):
    """[exam] for a given slug, else the slugs of every exam; an unknown exam is a CommandError."""
    if exam and catalog.get_exam(exam) is None:
        raise CommandError(f"No exam {exam!r}.")
    return [exam] if exam else [item.slug for item in catalog.list_exams()]

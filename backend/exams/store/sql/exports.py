from exams.store import models
from exams.store.records import ExportRecord
from exams.store.table.exports import QUEUE, enqueue, pdf_name  # noqa: F401

FIELDS = ("options", "status", "source_version", "requested_at", "generated_at", "size", "error")


def export_of(row):
    return ExportRecord(exam=row.exam, key=row.key, **{name: getattr(row, name) for name in FIELDS})


def get_export(exam_slug, key):
    row = models.Export.objects.filter(exam=exam_slug, key=key).first()
    return export_of(row) if row else None


def all_exports():
    """Every export record, keyed by (exam, key), in one query."""
    return {(row.exam, row.key): export_of(row) for row in models.Export.objects.all()}


def save_export(record):
    models.Export.objects.update_or_create(
        exam=record.exam, key=record.key, defaults={name: getattr(record, name) for name in FIELDS}
    )


def delete_for_exam(exam_slug):
    models.Export.objects.filter(exam=exam_slug).delete()

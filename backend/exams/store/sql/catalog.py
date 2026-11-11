from django.db import transaction
from django.db.models.functions import Lower

from exams.store import models
from exams.store.records import Exam, Provider

PROVIDER_FIELDS = ("name", "website_url", "logo", "levels", "deleted_at")
EXAM_FIELDS = (
    "provider",
    "code",
    "title",
    "is_retired",
    "description",
    "official_url",
    "level",
    "last_area_id",
    "counts",
    "version",
    "source_hash",
    "deleted_at",
)


def provider_of(row):
    return Provider(slug=row.slug, **{name: getattr(row, name) for name in PROVIDER_FIELDS})


def exam_of(row):
    areas = [{"id": area.area_id, "name": area.name, "position": area.position} for area in row.area_rows.all()]
    return Exam(slug=row.slug, areas=areas, **{name: getattr(row, name) for name in EXAM_FIELDS})


def exam_rows():
    return models.Exam.objects.prefetch_related("area_rows")


def list_providers(include_deleted=False):
    rows = models.Provider.objects.all() if include_deleted else models.Provider.objects.filter(deleted_at="")
    return [provider_of(row) for row in rows.order_by(Lower("name"))]


def get_provider(slug, include_deleted=False):
    row = models.Provider.objects.filter(slug=slug).first()
    return provider_of(row) if row and (include_deleted or not row.deleted_at) else None


def save_provider(provider):
    models.Provider.objects.update_or_create(
        slug=provider.slug, defaults={name: getattr(provider, name) for name in PROVIDER_FIELDS}
    )


def list_exams(provider=None, include_deleted=False):
    rows = exam_rows()
    if provider is not None:
        rows = rows.filter(provider=provider)
    if not include_deleted:
        rows = rows.filter(deleted_at="")
    return [exam_of(row) for row in rows.order_by("code")]


def get_exam(slug, include_deleted=False):
    row = exam_rows().filter(slug=slug).first()
    return exam_of(row) if row and (include_deleted or not row.deleted_at) else None


def save_exam(exam):
    with transaction.atomic():
        row, _ = models.Exam.objects.update_or_create(
            slug=exam.slug, defaults={name: getattr(exam, name) for name in EXAM_FIELDS}
        )
        row.area_rows.all().delete()
        models.ExamArea.objects.bulk_create(
            models.ExamArea(exam=row, area_id=area["id"], name=area["name"], position=area.get("position", 0))
            for area in exam.areas
        )


def remove_provider(slug):
    models.Provider.objects.filter(slug=slug).delete()


def remove_exam(slug):
    models.Exam.objects.filter(slug=slug).delete()

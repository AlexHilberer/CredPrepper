from exams.store import models
from exams.store.records import Panel

FIELDS = ("kind", "ref", "title", "html", "markdown", "created_by")


def panel_of(row):
    return Panel(exam=row.exam, id=row.key, **{name: getattr(row, name) for name in FIELDS})


def list_panels(exam_slug):
    return [panel_of(row) for row in models.Panel.objects.filter(exam=exam_slug).order_by("key")]


def list_panel_summaries(exam_slug):
    """Panels without their texts (id, kind, title, ref)."""
    rows = models.Panel.objects.filter(exam=exam_slug).defer("html", "markdown").order_by("key")
    return [Panel(exam=row.exam, id=row.key, kind=row.kind, ref=row.ref, title=row.title) for row in rows]


def get_panels(exam_slug, panel_ids):
    rows = models.Panel.objects.filter(exam=exam_slug, key__in=list(panel_ids))
    return {row.key: panel_of(row) for row in rows}


def get_panel(exam_slug, panel_id):
    row = models.Panel.objects.filter(exam=exam_slug, key=panel_id).first()
    return panel_of(row) if row else None


def delete_panel(exam_slug, panel_id):
    models.Panel.objects.filter(exam=exam_slug, key=panel_id).delete()


def delete_panels(exam_slug):
    models.Panel.objects.filter(exam=exam_slug).delete()


def save_panel(panel):
    models.Panel.objects.update_or_create(
        exam=panel.exam, key=panel.id, defaults={name: getattr(panel, name) for name in FIELDS}
    )

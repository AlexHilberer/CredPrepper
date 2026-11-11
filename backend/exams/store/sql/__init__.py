"""Test helper for the SQL store: empties every table of the SQL models."""

from django.apps import apps


def clear_all():
    """Delete every row of every SQL model (children before parents)."""
    models = [model for model in apps.get_app_config("exams").get_models()]
    for model in sorted(models, key=lambda model: -len(model._meta.related_objects)):
        model.objects.all().delete()

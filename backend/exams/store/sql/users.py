from azure.core.exceptions import ResourceNotFoundError
from django.db import transaction
from django.db.models.functions import Lower

from exams.store import models
from exams.store.records import User

USER_FIELDS = ("username", "display_name", "email", "role", "preferences", "password_hash", "entra_oid", "last_seen_at")


def user_of(row):
    maintained = [link.exam_slug for link in row.maintained_rows.order_by("position")]
    return User(id=row.id, maintained_exams=maintained, **{name: getattr(row, name) for name in USER_FIELDS})


def user_rows():
    return models.User.objects.prefetch_related("maintained_rows")


def list_users():
    return [user_of(row) for row in user_rows().order_by(Lower("username"))]


def get_user(user_id):
    row = user_rows().filter(id=user_id).first()
    return user_of(row) if row else None


def find_user(username):
    row = user_rows().filter(username__iexact=username).first()
    return user_of(row) if row else None


def save_user(user):
    with transaction.atomic():
        row, _ = models.User.objects.update_or_create(
            id=user.id, defaults={name: getattr(user, name) for name in USER_FIELDS}
        )
        row.maintained_rows.all().delete()
        models.UserMaintainedExam.objects.bulk_create(
            models.UserMaintainedExam(user=row, exam_slug=slug, position=position)
            for position, slug in enumerate(dict.fromkeys(user.maintained_exams))
        )


def update_user(user_id, change, create=None):
    """Change a stored user in place (`change(user)`) under a row lock; `create()` makes the user if missing."""
    with transaction.atomic():
        row = models.User.objects.select_for_update().filter(id=user_id).first()
        if row is None and create is None:
            raise ResourceNotFoundError(f"user {user_id} not found")
        user = user_of(row) if row else create()
        change(user)
        save_user(user)
        return user


def delete_user(user_id):
    models.User.objects.filter(id=user_id).delete()

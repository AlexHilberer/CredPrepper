from exams.store import models
from exams.store.records import Attempt

FIELDS = ("taken_at", "points", "max_points", "questions", "time_limit", "time_used", "finished_by")


def attempt_of(row):
    return Attempt(user=row.user, exam=row.exam, id=row.attempt_id, **{name: getattr(row, name) for name in FIELDS})


def save_attempt(attempt):
    models.Attempt.objects.update_or_create(
        exam=attempt.exam,
        user=attempt.user,
        attempt_id=attempt.id,
        defaults={name: getattr(attempt, name) for name in FIELDS},
    )


def list_attempts(user_id, exam_slug):
    """The user's attempts at an exam, newest first."""
    rows = models.Attempt.objects.filter(user=user_id, exam=exam_slug).order_by("-attempt_id")
    return [attempt_of(row) for row in rows]


def delete_attempt(user_id, exam_slug, attempt_id):
    models.Attempt.objects.filter(user=user_id, exam=exam_slug, attempt_id=attempt_id).delete()


def delete_attempts(user_id, exam_slug):
    models.Attempt.objects.filter(user=user_id, exam=exam_slug).delete()


def delete_for_user(user_id):
    """Every attempt of one person at any exam."""
    models.Attempt.objects.filter(user=user_id).delete()


def delete_for_exam(exam_slug):
    models.Attempt.objects.filter(exam=exam_slug).delete()

from uuid import uuid4

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from .models import ContextPanel, Exam, Question


def apply_content(question, cleaned, user):
    """Copy validated content onto a question; any change sends it back to review."""
    panel = cleaned["panel"]
    if cleaned["new_panel"]:
        panel = ContextPanel.objects.create(exam=question.exam, ref=f"user/{uuid4().hex}", created_by=user, **cleaned["new_panel"])
    for field in ["type", "area", "stem", "explanation", "answer_text", "payload"]:
        setattr(question, field, cleaned[field])
    question.panel = panel
    question.status = Question.Status.UNVERIFIED
    question.verified_by = None
    question.verified_at = None


@transaction.atomic
def create_submission(exam, cleaned, user):
    """Save a validated question as unverified, numbered after the exam's last question."""
    # Lock the exam row so concurrent submissions cannot pick the same number.
    Exam.objects.select_for_update().get(pk=exam.pk)
    number = (exam.questions.aggregate(highest=Max("number"))["highest"] or 0) + 1
    question = Question(exam=exam, number=number, created_by=user)
    apply_content(question, cleaned, user)
    question.save()
    return question


@transaction.atomic
def update_submission(question, cleaned, user):
    apply_content(question, cleaned, user)
    question.updated_by = user
    question.updated_at = timezone.now()
    question.save()
    return question


def verify_question(question, user):
    question.status = Question.Status.VERIFIED
    question.verified_by = user
    question.verified_at = timezone.now()
    question.save(update_fields=["status", "verified_by", "verified_at"])
    return question

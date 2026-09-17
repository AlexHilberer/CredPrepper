from uuid import uuid4

from django.db import transaction
from django.db.models import Max

from .models import ContextPanel, Exam, Question


@transaction.atomic
def create_submission(exam, cleaned, user):
    """Save a validated question as unverified, numbered after the exam's last question."""
    # Lock the exam row so concurrent submissions cannot pick the same number.
    Exam.objects.select_for_update().get(pk=exam.pk)
    number = (exam.questions.aggregate(highest=Max("number"))["highest"] or 0) + 1
    panel = cleaned["panel"]
    if cleaned["new_panel"]:
        panel = ContextPanel.objects.create(exam=exam, ref=f"user/{uuid4().hex}", created_by=user, **cleaned["new_panel"])
    return Question.objects.create(
        exam=exam,
        number=number,
        type=cleaned["type"],
        status=Question.Status.UNVERIFIED,
        area=cleaned["area"],
        stem=cleaned["stem"],
        explanation=cleaned["explanation"],
        answer_text=cleaned["answer_text"],
        payload=cleaned["payload"],
        panel=panel,
        created_by=user,
    )

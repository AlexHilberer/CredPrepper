from django.conf import settings
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from exams.accounts.permissions import Permissions
from exams.ai import embeddings
from exams.ai.foundry import EmbeddingUnavailable, is_enabled
from exams.catalog.lookups import load_exam
from exams.core.errors import BudgetBlocked
from exams.core.exceptions import TemporarilyUnavailable
from exams.core.inputs import body, is_whole
from exams.questions.lookups import exam_questions
from exams.questions.question_validation import MAX_LONG_TEXT
from exams.store.records import QUESTION_TYPES


def check_draft(data):
    errors = {}
    if data.get("type") not in QUESTION_TYPES:
        errors["type"] = f"Choose one of {QUESTION_TYPES}."
    if not isinstance(data.get("stem"), str) or len(data["stem"]) > MAX_LONG_TEXT:
        errors["stem"] = f"Send the question text, at most {MAX_LONG_TEXT} characters."
    if not isinstance(data.get("answer_text", ""), str):
        errors["answer_text"] = "Send text."
    if not isinstance(data.get("payload", {}), dict):
        errors["payload"] = "Send a JSON object."
    if data.get("exclude_number") is not None and not is_whole(data["exclude_number"]):
        errors["exclude_number"] = "Send a whole number."
    if not isinstance(data.get("panel_id", ""), str):
        errors["panel_id"] = "Send the id of the case study or scenario, or leave it empty."
    if errors:
        raise ValidationError(errors)


class SimilarQuestions(APIView):
    """Questions of the exam that read like the draft in the body, to spot duplicates before saving."""

    def post(self, request, slug):
        exam = load_exam(slug)
        data = body(request)
        check_draft(data)
        envelope = {
            "enabled": is_enabled(),
            "threshold": settings.SIMILARITY_THRESHOLD,
            "strong_threshold": settings.SIMILARITY_STRONG,
            "results": [],
        }
        if not envelope["enabled"]:
            return Response(envelope)
        try:
            found = embeddings.search(
                exam.slug,
                data["type"],
                data["stem"],
                data.get("answer_text", ""),
                data.get("payload", {}),
                data.get("exclude_number"),
                data.get("panel_id", ""),
            )
        except BudgetBlocked:
            raise
        except EmbeddingUnavailable as error:
            raise TemporarilyUnavailable("The duplicate check is not available right now.") from error
        shown = exam_questions(exam, [number for _, number in found], Permissions(request.user))
        envelope["results"] = [
            {"score": round(score, 4), "question": shown[number]} for score, number in found if number in shown
        ]
        return Response(envelope)

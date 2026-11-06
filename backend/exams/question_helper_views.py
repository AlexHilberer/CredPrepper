import logging

from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from . import question_helper
from .bulk_import import llm
from .inputs import body
from .lookups import load_exam

logger = logging.getLogger(__name__)


class QuestionHelperTurn(APIView):
    """`POST /api/exams/<slug>/helper/turn/` for any signed-in user: one message to the question assistant."""

    def post(self, request, slug):
        exam = load_exam(slug)
        data = body(request)
        message = data.get("message", "")
        links = data.get("images") or []
        draft = data.get("draft") if isinstance(data.get("draft"), dict) else {}
        history = data.get("history") if isinstance(data.get("history"), list) else []
        if not isinstance(message, str) or len(message) > question_helper.MAX_MESSAGE_CHARS:
            raise ValidationError({"message": f"Write at most {question_helper.MAX_MESSAGE_CHARS} characters."})
        if not isinstance(links, list) or len(links) > question_helper.MAX_IMAGES:
            raise ValidationError({"images": f"Attach at most {question_helper.MAX_IMAGES} pictures."})
        if not message.strip() and not links:
            raise ValidationError({"message": "Write a message or attach a picture."})
        try:
            return Response(question_helper.turn(exam, message, links, draft, history))
        except llm.LlmError as error:
            logger.warning("The question assistant could not answer: %r", error)
            return Response({"detail": "The assistant could not answer right now. Please try again."}, status=503)

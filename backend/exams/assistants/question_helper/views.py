import logging
from types import SimpleNamespace

from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from exams.accounts.quota import consume
from exams.ai import llm
from exams.assistants.question_helper import turn as question_helper
from exams.catalog.lookups import load_exam
from exams.core.inputs import body

logger = logging.getLogger(__name__)
MAX_AREAS = 60
MAX_AREA_NAME = 255


def new_exam_from(data):
    """A stand-in for an exam that does not exist yet (an import that creates one): the area names travel with the message."""
    names = data.get("areas")
    if (
        not isinstance(names, list)
        or not 0 < len(names) <= MAX_AREAS
        or any(not isinstance(name, str) or not name.strip() or len(name) > MAX_AREA_NAME for name in names)
    ):
        raise ValidationError({"areas": "Send the area names of the new exam."})
    label = data.get("exam_label") if isinstance(data.get("exam_label"), str) else ""
    areas = [{"id": position, "name": name.strip()} for position, name in enumerate(names, 1)]
    return SimpleNamespace(
        code=label.strip()[:120] or "new exam", title="a new exam that is being imported", areas=areas
    )


class QuestionHelperTurn(APIView):
    """`POST /api/exams/<slug>/helper/turn/` (or `/api/helper/turn/` with the `areas` of an exam that is still being
    imported) for any signed-in user: one message to the question assistant.
    """

    def post(self, request, slug=None):
        data = body(request)
        exam = load_exam(slug) if slug else new_exam_from(data)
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
        consume(request.user, "helper_turns")
        try:
            return Response(question_helper.turn(exam, message, links, draft, history))
        except llm.LlmError as error:
            logger.warning("The question assistant could not answer: %r", error)
            return Response({"detail": "The assistant could not answer right now. Please try again."}, status=503)

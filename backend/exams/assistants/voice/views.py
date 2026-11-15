import logging

from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from exams.accounts.quota import consume
from exams.accounts.permissions import IsAppAdmin
from exams.ai.llm import LlmError
from exams.assistants.history import is_chat_turn
from exams.assistants.mcp_data import service
from exams.assistants.voice import turn as voice
from exams.core.inputs import body

logger = logging.getLogger(__name__)
MAX_UTTERANCE = 1000
MAX_HISTORY = 12
MAX_HISTORY_CHARS = 1500


def clean_history(history):
    """The last turns of the conversation as the page keeps them; anything else is a 400."""
    if history is None:
        return []
    valid = isinstance(history, list) and all(is_chat_turn(item) for item in history)
    if not valid:
        raise ValidationError({"history": "Send a list of {role: user or assistant, content}."})
    return [{"role": item["role"], "content": item["content"][:MAX_HISTORY_CHARS]} for item in history[-MAX_HISTORY:]]


class ModelUnavailable(APIException):
    status_code = 502
    default_detail = "The voice model did not answer. Try again."


class VoiceTurn(APIView):
    """Admin-only prototype of voice practice: one spoken turn in, the next thing to say out."""

    permission_classes = [IsAppAdmin]

    def post(self, request):
        data = body(request)
        exam, token, utterance, command = (data.get(key) or "" for key in ("exam", "token", "utterance", "command"))
        if not all(isinstance(value, str) for value in (exam, token, utterance, command)) or not exam:
            raise ValidationError({"exam": "Send the exam code."})
        if len(utterance) > MAX_UTTERANCE or command not in ("", *voice.COMMANDS):
            raise ValidationError({"utterance": f"Send at most {MAX_UTTERANCE} characters and a known command."})
        consume(request.user, "voice_turns")
        try:
            return Response(
                voice.turn(request.user, exam, token, utterance.strip(), command, clean_history(data.get("history")))
            )
        except service.AssistantError as error:
            raise ValidationError({"detail": str(error)}) from error
        except LlmError as error:
            logger.warning("The voice model could not answer: %r", error)
            raise ModelUnavailable() from error

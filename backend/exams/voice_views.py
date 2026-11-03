from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .assistant import service, voice
from .bulk_import.llm import LlmError
from .inputs import body
from .permissions import IsAppAdmin

MAX_UTTERANCE = 1000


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
        try:
            return Response(voice.turn(request.user, exam, token, utterance.strip(), command))
        except service.AssistantError as error:
            raise ValidationError({"detail": str(error)}) from error
        except LlmError as error:
            raise ModelUnavailable(str(error)) from error

from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import trash
from .admin_api import IsAppAdmin
from .permissions import Permissions
from .serializers import question_data
from .store import catalog


class DeletedItems(APIView):
    """Everything that was deleted and can still be restored."""

    permission_classes = [IsAuthenticated, IsAppAdmin]

    def get(self, request):
        return Response({"questions": trash.deleted_questions(), "exams": trash.deleted_exams(), "providers": trash.deleted_providers()})


class DeletedQuestion(APIView):
    """One deleted question in the shape the exam pages show, so an admin can read it before restoring or purging."""

    permission_classes = [IsAuthenticated, IsAppAdmin]

    def get(self, request, question_id):
        question = trash.deleted_question(question_id)
        exam = catalog.get_exam(question.exam, include_deleted=True)
        if exam is None:
            raise NotFound("No such exam.")
        panels = catalog.get_panels(question.exam, [question.panel_id] if question.panel_id else [])
        return Response(question_data(question, exam, panels, Permissions(request.user)))


def target_of(request):
    data = request.data if isinstance(request.data, dict) else {}
    kind, item_id = data.get("kind"), data.get("id")
    if kind not in trash.KINDS or not isinstance(item_id, str) or not item_id:
        raise ValidationError({"kind": f"Send a kind ({list(trash.KINDS)}) and the id of a deleted item."})
    return kind, item_id


class RestoreItem(APIView):
    permission_classes = [IsAuthenticated, IsAppAdmin]

    def post(self, request):
        trash.restore(*target_of(request))
        return Response(status=204)


class PurgeItem(APIView):
    """Admins delete a deleted item for good; the item must have been deleted first."""

    permission_classes = [IsAuthenticated, IsAppAdmin]

    def post(self, request):
        trash.purge(*target_of(request))
        return Response(status=204)

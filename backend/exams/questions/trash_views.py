from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from exams.accounts.permissions import IsAppAdmin, Permissions
from exams.core.inputs import body
from exams.questions import trash
from exams.questions.serializers import question_data
from exams.store import catalog
from exams.store import panels as panel_store


class DeletedItems(APIView):
    permission_classes = [IsAuthenticated, IsAppAdmin]

    def get(self, request):
        listed, total = trash.deleted_questions()
        return Response(
            {
                "questions": listed,
                "questions_total": total,
                "exams": trash.deleted_exams(),
                "providers": trash.deleted_providers(),
            }
        )


class DeletedQuestion(APIView):
    """One deleted question in the shape the exam pages show, so an admin can read it before restoring or purging."""

    permission_classes = [IsAuthenticated, IsAppAdmin]

    def get(self, request, question_id):
        question = trash.deleted_question(question_id)
        exam = catalog.get_exam(question.exam, include_deleted=True)
        if exam is None:
            raise NotFound("No such exam.")
        panels = panel_store.get_panels(question.exam, [question.panel_id] if question.panel_id else [])
        return Response(question_data(question, exam, panels, Permissions(request.user)))


def target_of(request):
    data = body(request)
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
    permission_classes = [IsAuthenticated, IsAppAdmin]

    def post(self, request):
        trash.purge(*target_of(request))
        return Response(status=204)

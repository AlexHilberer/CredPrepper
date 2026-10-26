from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .lookups import question_cards
from .pagination import paginate
from .permissions import IsAppAdmin, Permissions
from .problems import PROBLEM_LABELS, problem_rows, problems_of
from .serializers import count_by, exam_filter_list
from .store import catalog

STATES = ("all", "open", "accepted")


def matches(problem, kind, state):
    return (not kind or problem["id"] == kind) and (state == "all" or problem["accepted"] == (state == "accepted"))


class AdminProblems(APIView):

    permission_classes = [IsAuthenticated, IsAppAdmin]

    def get(self, request):
        kind, state, wanted = request.query_params.get("problem", ""), request.query_params.get("state", "all"), request.query_params.get("exam")
        if kind and kind not in PROBLEM_LABELS:
            raise ValidationError({"problem": f"Choose one of {list(PROBLEM_LABELS)}."})
        if state not in STATES:
            raise ValidationError({"state": f"Choose one of {list(STATES)}."})
        exams = {exam.slug: exam for exam in catalog.list_exams()}
        rows = [row for row in problem_rows(exams) if any(matches(problem, kind, state) for problem in problems_of(row))]
        counts = count_by(rows, "exam")
        shown = sorted((row for row in rows if not wanted or row["exam"] == wanted), key=lambda row: (exams[row["exam"]].code, row["number"]))
        envelope, page_rows = paginate(request, shown)
        return Response({**envelope, "results": question_cards(page_rows, exams, Permissions(request.user)), "exams": exam_filter_list(exams, counts)})

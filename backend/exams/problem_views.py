from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .admin_api import IsAppAdmin
from .pagination import paginate
from .permissions import Permissions
from .problems import PROBLEM_LABELS, problem_rows, problems_of
from .question_views import panels_of
from .serializers import question_data
from .store import catalog, questions

STATES = ("all", "open", "accepted")


def matches(problem, kind, state):
    return (not kind or problem["id"] == kind) and (state == "all" or problem["accepted"] == (state == "accepted"))


class AdminProblems(APIView):
    """Every question with a problem, open or accepted, filtered by exam, problem kind and state."""

    permission_classes = [IsAuthenticated, IsAppAdmin]

    def get(self, request):
        kind, state, wanted = request.query_params.get("problem", ""), request.query_params.get("state", "all"), request.query_params.get("exam")
        if kind and kind not in PROBLEM_LABELS:
            raise ValidationError({"problem": f"Choose one of {list(PROBLEM_LABELS)}."})
        if state not in STATES:
            raise ValidationError({"state": f"Choose one of {list(STATES)}."})
        exams = {exam.slug: exam for exam in catalog.list_exams()}
        rows = [row for row in problem_rows(exams) if any(matches(problem, kind, state) for problem in problems_of(row))]
        counts = {}
        for row in rows:
            counts[row["exam"]] = counts.get(row["exam"], 0) + 1
        shown = sorted((row for row in rows if not wanted or row["exam"] == wanted), key=lambda row: (exams[row["exam"]].code, row["number"]))
        envelope, page_rows = paginate(request, shown)
        full = questions.fetch((row["exam"], row["number"]) for row in page_rows)
        panels, permissions = {slug: panels_of(slug) for slug in {row["exam"] for row in page_rows}}, Permissions(request.user)
        results = [
            {**question_data(full[(row["exam"], row["number"])], exams[row["exam"]], panels[row["exam"]], permissions),
             "exam_slug": row["exam"], "exam_code": exams[row["exam"]].code, "provider_slug": exams[row["exam"]].provider, "problems": problems_of(row)}
            for row in page_rows if (row["exam"], row["number"]) in full
        ]
        listed = [{"slug": slug, "code": exams[slug].code, "count": counts[slug], "areas": [{"id": area["id"], "name": area["name"]} for area in exams[slug].areas]} for slug in sorted(counts, key=lambda slug: exams[slug].code)]
        return Response({**envelope, "results": results, "exams": listed})

from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from exams.accounts.permissions import Permissions
from exams.catalog.serializers import count_by, exam_filter_list
from exams.core.pagination import paginate
from exams.questions import browse
from exams.questions.flags import open_groups as open_flag_groups
from exams.questions.lookups import question_cards
from exams.questions.problems import PROBLEM_LABELS, STATES, problems_of

REVIEW_KINDS = ("unverified", "problems", "flags", "retired")


class ReviewList(APIView):
    """Questions that need work in the exams the user maintains: `kind=unverified` (oldest first) or
    `kind=problems` (such as no area; `state` open, accepted or all).
    """

    def get(self, request):
        permissions = Permissions(request.user)
        permissions.require_any_maintained("Only maintainers can review questions.")
        kind = request.query_params.get("kind", "unverified")
        if kind not in REVIEW_KINDS:
            raise ValidationError({"kind": f"Choose one of {list(REVIEW_KINDS)}."})
        problem = request.query_params.get("problem", "")
        if problem and problem not in PROBLEM_LABELS:
            raise ValidationError({"problem": f"Choose one of {list(PROBLEM_LABELS)}."})
        state = request.query_params.get("state", "open")
        if state not in STATES:
            raise ValidationError({"state": f"Choose one of {list(STATES)}."})
        exams = {exam.slug: exam for exam in permissions.maintained_exams()}
        found = {
            "unverified": browse.rows_for("unverified", exams),
            "problems": browse.rows_for("problems", exams),
            "flags": [],  # listed by /api/review/flags/; here only counted
            "retired": browse.rows_for("retired", exams),
        }
        open_problems = {}
        for row in found["problems"]:
            for item in problems_of(row):
                open_problems[item["id"]] = open_problems.get(item["id"], 0) + (not item["accepted"])
        rows = browse.rows_for("problems", exams, problem=problem, state=state) if kind == "problems" else found[kind]
        counts = count_by(rows, "exam")
        wanted = request.query_params.get("exam")
        order = (
            (lambda row: (row["created_at"], row["exam"], row["number"]))
            if kind == "unverified"
            else (lambda row: (exams[row["exam"]].code, row["number"]))
        )
        shown = sorted((row for row in rows if not wanted or row["exam"] == wanted), key=order)
        envelope, page_rows = paginate(request, shown)
        return Response(
            {
                **envelope,
                "results": question_cards(page_rows, exams, permissions),
                "kind": kind,
                "kinds": {**{name: len(items) for name, items in found.items()}, "flags": len(open_flag_groups(exams))},
                "problem_kinds": open_problems,
                "exams": exam_filter_list(exams, counts),
            }
        )

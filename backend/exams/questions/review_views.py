from rest_framework.response import Response
from rest_framework.views import APIView

from exams.accounts.permissions import Permissions
from exams.catalog.serializers import count_by, exam_filter_list
from exams.core.pagination import paginate
from exams.questions import browse
from exams.questions.flags import open_groups as open_flag_groups
from exams.questions.lookups import maintained_by_slug, question_cards
from exams.questions.params import choice
from exams.questions.problems import problem_filter, problems_of

REVIEW_KINDS = ("unverified", "problems", "flags", "retired")


class ReviewList(APIView):
    """Questions that need work in the exams the user maintains: `kind=unverified` (oldest first) or
    `kind=problems` (such as no area; `state` open, accepted or all).
    """

    def get(self, request):
        permissions = Permissions(request.user)
        exams = maintained_by_slug(permissions, "Only maintainers can review questions.")
        kind = choice(request, "kind", REVIEW_KINDS, "unverified")
        problem, state = problem_filter(request)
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
        shown = browse.sorted_rows([row for row in rows if not wanted or row["exam"] == wanted], kind, exams)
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

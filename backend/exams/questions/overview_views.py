from rest_framework.response import Response
from rest_framework.views import APIView

from exams.accounts.permissions import Permissions
from exams.catalog.area_views import area_summary
from exams.catalog.serializers import count_by, exam_filter_list
from exams.questions import browse, flags
from exams.questions.check_views import exam_checks
from exams.questions.lookups import maintained_by_slug


class ReviewOverview(APIView):
    """Everything the exam maintenance page shows besides the list, from one scan of the exam rows and one
    pass over the stored checks: open flag counts, preset `counts`, the `verifier` numbers, and for one exam
    (`exam`) its `checks` and `areas`. Takes the `exam`, `area`, `type` and `verdict` params of the browse list.
    """

    def get(self, request):
        maintained = maintained_by_slug(Permissions(request.user), "Only maintainers can review questions.")
        exams = browse.scoped_exams(request, maintained)
        filters = browse.request_filters(request)
        stored = browse.stored_checks(exams)
        lean = browse.lean_rows(exams)
        scope = browse.narrowed(lean, area=filters["area"], kind=filters["kind"])
        live = [row for row in scope if not row["retired"]]
        counts = browse.preset_counts(browse.narrowed(scope, verdict=filters["verdict"], stored=stored), stored)
        groups = flags.open_groups(maintained)
        return Response(
            {
                "flag_review_count": len(groups),
                "flag_exams": exam_filter_list(
                    maintained, count_by(({"exam": slug} for slug, _, _ in groups), "exam"), with_areas=False
                ),
                "counts": counts,
                "verifier": {
                    "findings": counts["findings"],
                    "unchecked": counts["unchecked"],
                    "ok": sum(browse.verdict_of(row, stored) == "ok" for row in live),
                    "all": len(live),
                },
                **self.of_exam(request, exams, stored, lean),
            }
        )

    @staticmethod
    def of_exam(request, exams, stored, lean):
        """`checks` and `areas` of the one exam in scope, from the rows and checks already read."""
        if not request.query_params.get("exam"):
            return {"checks": None, "areas": None}
        slug, exam = next(iter(exams.items()))
        live = [row for row in lean if not row["retired"]]
        return {
            "checks": exam_checks(exam, list(stored[slug].values()), live) if slug in stored else None,
            "areas": area_summary(exam, live),
        }

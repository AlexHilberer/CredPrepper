from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from exams.accounts.permissions import Permissions
from exams.core.pagination import paginate
from exams.questions import browse, verification
from exams.questions.lookups import cards_of, exam_ref, maintained_by_slug
from exams.questions.params import choice
from exams.questions.problems import problem_filter, problems_of
from exams.questions.question_views import area_filter, type_filter
from exams.store import questions

MIN_SEARCH = 3


class BrowseQuestions(APIView):
    """One list of questions for maintainers and admins: a `preset` (unverified, problems, retired, unchecked,
    findings, all) in one exam (`exam`) or every exam the user maintains, narrowed by `q`, `area`, `type` and
    `verdict`, with the size of every preset in `counts` and the ids of all matches in `all_ids`.
    """

    def get(self, request):
        permissions = Permissions(request.user)
        exams = maintained_by_slug(permissions, "Only maintainers can browse questions.")
        slug = request.query_params.get("exam", "")
        if slug:
            if slug not in exams:
                raise PermissionDenied("Only maintainers of this exam can browse its questions.")
            exams = {slug: exams[slug]}
        preset = choice(request, "preset", browse.PRESETS, "unverified")
        problem, state = problem_filter(request)
        verdicts = request.query_params.getlist("verdict")
        unknown = [verdict for verdict in verdicts if verdict not in verification.VERDICTS]
        if unknown:
            raise ValidationError(
                {"verdict": f"Unknown verdict {unknown}; expected any of {list(verification.VERDICTS)}."}
            )
        text = request.query_params.get("q", "").strip()
        if text and not slug and len(text) < MIN_SEARCH:
            raise ValidationError({"q": f"Type at least {MIN_SEARCH} characters to search all exams."})
        areas, types = request.query_params.getlist("area"), request.query_params.getlist("type")
        filters = {
            "area": area_filter(areas) if areas else None,
            "kind": type_filter(types) if types else None,
            "verdict": verdicts,
        }
        stored = browse.stored_checks(exams)
        rows = browse.rows_for(preset, exams, stored, problem, state, loose=preset == "unchecked", **filters)
        if preset == "unchecked":
            rows = browse.with_stale(rows, stored)
        rows = browse.search(request, rows)
        rows = browse.sorted_rows(rows, preset, exams)
        envelope, page_rows = paginate(request, rows)
        return Response(
            {
                **envelope,
                "results": self.cards(page_rows, exams, stored, permissions),
                "all_ids": [f"{row['exam']}.{row['number']}" for row in rows][: browse.MAX_SELECTED],
                "counts": self.counts(exams, stored, filters),
            }
        )

    @staticmethod
    def cards(page_rows, exams, stored, permissions):
        def build(row, question, data):
            check = stored.get(row["exam"], {}).get(row["number"])
            return {
                "id": question.id,
                **exam_ref(exams[row["exam"]]),
                "question": data,
                "check": verification.check_data(check, question) if check else None,
                "problems": problems_of(row),
            }

        return cards_of(page_rows, exams, permissions, build)

    @staticmethod
    def counts(exams, stored, filters):
        """The size of every preset from light rows and stored checks only (a stale check counts as checked)."""
        rows = browse.narrowed(
            [row for row in questions.scan(retired="show") if row["exam"] in exams], stored=stored, **filters
        )
        counts = {preset: 0 for preset in browse.PRESETS}
        for row in rows:
            for preset in counts:
                counts[preset] += browse.in_preset(preset, row, stored)
        return counts

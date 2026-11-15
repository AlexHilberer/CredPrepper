from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from exams.accounts.permissions import Permissions
from exams.core.pagination import paginate
from exams.questions import browse, verification
from exams.questions.lookups import panels_for
from exams.questions.problems import PROBLEM_LABELS, STATES, problems_of
from exams.questions.question_views import area_filter, type_filter
from exams.questions.serializers import question_data
from exams.store import questions

MIN_SEARCH = 3


def choice(request, name, allowed, default):
    value = request.query_params.get(name, default)
    if value not in allowed:
        raise ValidationError({name: f"Choose one of {list(allowed)}."})
    return value


class BrowseQuestions(APIView):
    """One list of questions for maintainers and admins: a `preset` (unverified, problems, retired, unchecked,
    findings, all) in one exam (`exam`) or every exam the user maintains, narrowed by `q`, `area`, `type` and
    `verdict`, with the size of every preset in `counts` and the ids of all matches in `all_ids`.
    """

    def get(self, request):
        permissions = Permissions(request.user)
        permissions.require_any_maintained("Only maintainers can browse questions.")
        exams = {exam.slug: exam for exam in permissions.maintained_exams()}
        slug = request.query_params.get("exam", "")
        if slug:
            if slug not in exams:
                raise PermissionDenied("Only maintainers of this exam can browse its questions.")
            exams = {slug: exams[slug]}
        preset = choice(request, "preset", browse.PRESETS, "unverified")
        problem = request.query_params.get("problem", "")
        if problem and problem not in PROBLEM_LABELS:
            raise ValidationError({"problem": f"Choose one of {list(PROBLEM_LABELS)}."})
        state = choice(request, "state", STATES, "open")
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
        if preset == "unverified":
            rows.sort(key=lambda row: (row["created_at"], row["exam"], row["number"]))
        else:
            rows.sort(key=lambda row: (exams[row["exam"]].code, row["number"]))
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
        full = questions.fetch((row["exam"], row["number"]) for row in page_rows)
        panels = panels_for(full.values())
        results = []
        for row in page_rows:
            question = full.get((row["exam"], row["number"]))
            if question is None:
                continue
            exam = exams[row["exam"]]
            check = stored.get(row["exam"], {}).get(row["number"])
            results.append(
                {
                    "id": question.id,
                    "exam_slug": exam.slug,
                    "exam_code": exam.code,
                    "provider_slug": exam.provider,
                    "question": question_data(question, exam, panels.get(exam.slug, {}), permissions),
                    "check": verification.check_data(check, question) if check else None,
                    "problems": problems_of(row),
                }
            )
        return results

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

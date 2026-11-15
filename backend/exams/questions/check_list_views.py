from concurrent.futures import ThreadPoolExecutor

from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from exams.accounts.permissions import Permissions
from exams.core.inputs import body
from exams.core.pagination import paginate
from exams.questions import verification
from exams.questions.check_views import FINDINGS, require_admin
from exams.questions.lookups import panels_for
from exams.questions.question_views import text_filter
from exams.questions.serializers import question_data
from exams.store import checks, questions
from exams.store.records import now_iso

SHOWS = ("unchecked", "findings", "all")
MAX_SELECTED = 300
SEARCH_THREADS = 8
MIN_SEARCH = 3


def checkable_exams(permissions):
    """The exams the user maintains whose provider has a documentation source, by slug."""
    if not permissions.is_admin and not permissions.maintained_slugs:
        raise PermissionDenied("Only maintainers can see checks.")
    return {exam.slug: exam for exam in permissions.maintained_exams() if verification.checkable(exam)}


def split_ids(ids, exams):
    """{exam slug: sorted numbers} for ids like `az-900.12` of known exams."""
    found = {}
    for question_id in ids:
        slug, _, number = str(question_id).rpartition(".")
        if slug in exams and number.isascii() and number.isdigit():
            found.setdefault(slug, set()).add(int(number))
    return {slug: sorted(numbers) for slug, numbers in found.items()}


class CheckQuestions(APIView):
    """A page of questions with their stored check: one exam (`exam`) or every exam the user maintains, narrowed
    by `show` (unchecked, findings, all) and by `q`, a full-text search over the question and its answers.
    """

    def get(self, request):
        permissions = Permissions(request.user)
        exams = checkable_exams(permissions)
        slug = request.query_params.get("exam", "")
        if slug:
            if slug not in exams:
                raise PermissionDenied("Only maintainers of this exam can see its checks.")
            exams = {slug: exams[slug]}
        show = request.query_params.get("show", "unchecked")
        if show not in SHOWS:
            raise ValidationError({"show": f"Choose one of {list(SHOWS)}."})
        if request.query_params.get("q", "").strip() and not slug and len(request.query_params["q"].strip()) < MIN_SEARCH:
            raise ValidationError({"q": f"Type at least {MIN_SEARCH} characters to search all exams."})
        stored = {slug: {check.number: check for check in checks.list_checks(slug)} for slug in exams}
        rows = {
            slug: [
                row
                for row in questions.scan(slug)
                if show == "all"
                or (show == "unchecked" and getattr(stored[slug].get(row["number"]), "verdict", "failed") == "failed")
                or (show == "findings" and getattr(stored[slug].get(row["number"]), "verdict", "") in FINDINGS)
            ]
            for slug in exams
        }
        if request.query_params.get("q", "").strip():
            with ThreadPoolExecutor(SEARCH_THREADS) as pool:
                kept = pool.map(lambda slug: text_filter(request, slug, rows[slug]), rows)
            rows = dict(zip(rows, kept))
        ordered = [(slug, row) for slug in sorted(rows, key=lambda slug: exams[slug].code) for row in rows[slug]]
        meta, page = paginate(request, ordered)
        full = questions.fetch((slug, row["number"]) for slug, row in page)
        panels = panels_for(full.values())
        results = []
        for slug, row in page:
            question = full.get((slug, row["number"]))
            if question:
                check = stored[slug].get(question.number)
                results.append(
                    {
                        "id": question.id,
                        "exam_slug": slug,
                        "exam_code": exams[slug].code,
                        "provider_slug": exams[slug].provider,
                        "question": question_data(question, exams[slug], panels.get(slug, {}), permissions),
                        "check": verification.check_data(check, question) if check else None,
                    }
                )
        return Response(
            {**meta, "results": results, "all_ids": [f"{slug}.{row['number']}" for slug, row in ordered][:MAX_SELECTED]}
        )


class CheckSelected(APIView):
    """Queues checks for chosen questions, even ones checked before (admins; `questions` are ids like `az-900.12`),
    and counts how many of them have a check newer than `since` (GET, with `questions` comma separated).
    """

    def post(self, request):
        require_admin(request)
        permissions = Permissions(request.user)
        exams = checkable_exams(permissions)
        ids = body(request).get("questions")
        if not isinstance(ids, list) or not all(isinstance(item, str) for item in ids):
            raise ValidationError({"questions": "Send a list of question ids."})
        queued = 0
        for slug, numbers in split_ids(ids[:MAX_SELECTED], exams).items():
            known = {row["number"] for row in questions.scan(slug)}
            numbers = [number for number in numbers if number in known]
            if numbers:
                verification.enqueue(slug, numbers)
                queued += len(numbers)
        return Response({"queued": queued, "since": now_iso()}, status=202 if queued else 200)

    def get(self, request):
        exams = checkable_exams(Permissions(request.user))
        since = request.query_params.get("since", "")
        ids = [item for item in request.query_params.get("questions", "").split(",") if item][:MAX_SELECTED]
        done = 0
        for slug, numbers in split_ids(ids, exams).items():
            done += sum(
                check.number in numbers and check.checked_at >= since for check in checks.list_checks(slug)
            )
        return Response({"checked_since": done})

from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from exams.accounts.permissions import Permissions, require_maintainer
from exams.core.inputs import body, is_whole
from exams.core.pagination import paginate
from exams.questions import verification
from exams.questions.lookups import load_question, panels_for
from exams.questions.serializers import question_data
from exams.store import catalog, checks, questions
from exams.store.records import now_iso

FINDINGS = ("outdated", "answer_differs", "ambiguous")
SHOWS = ("unchecked", "findings", "all")
MAX_SELECTED = 300


def exam_for(slug, permissions):
    exam = catalog.get_exam(slug)
    if exam is None:
        raise NotFound("Exam not found.")
    require_maintainer(permissions, exam.slug, "Only maintainers of this exam can run checks.")
    return exam


def require_admin(request):
    if not request.user.is_admin:
        raise PermissionDenied("Only admins can run checks, they cost model time.")


def require_checkable(exam):
    if not verification.checkable(exam):
        raise ValidationError({"exam": "No documentation source is set up for this provider yet."})


class QuestionCheck(APIView):
    """The stored check of one question (GET, maintainers), or a request for a new one (POST, admins)."""

    def get(self, request, pk):
        question, exam = load_question(pk)
        require_maintainer(Permissions(request.user), exam.slug, "Only maintainers of this exam can see checks.")
        stored = checks.get_check(exam.slug, question.number)
        return Response(
            {
                "checkable": verification.checkable(exam),
                "check": verification.check_data(stored, question) if stored else None,
            }
        )

    def post(self, request, pk):
        require_admin(request)
        question, exam = load_question(pk)
        require_checkable(exam)
        verification.enqueue(exam.slug, [question.number])
        return Response({"queued": 1}, status=202)


class ExamChecks(APIView):
    """What the checks of an exam found (GET, maintainers), or a request to check its unchecked questions (POST, admins)."""

    def get(self, request, slug):
        exam = exam_for(slug, Permissions(request.user))
        found = checks.list_checks(exam.slug)
        since = request.query_params.get("since", "")
        summary = {}
        for check in found:
            summary[check.verdict] = summary.get(check.verdict, 0) + 1
        return Response(
            {
                "checkable": verification.checkable(exam),
                "checked": len(found),
                "pending": max(exam.counts.get("questions", 0) - len(found), 0),
                "summary": summary,
                "checked_since": sum(check.checked_at >= since for check in found) if since else 0,
                "findings": [
                    {"number": check.number, **verification.check_data(check)}
                    for check in found
                    if check.verdict in FINDINGS
                ],
            }
        )

    def post(self, request, slug):
        require_admin(request)
        exam = exam_for(slug, Permissions(request.user))
        require_checkable(exam)
        data = body(request)
        numbers = data.get("numbers")
        if numbers is not None:
            if not isinstance(numbers, list) or not all(is_whole(number) for number in numbers):
                raise ValidationError({"numbers": "Send a list of question numbers."})
            known = {row["number"] for row in questions.scan(exam.slug)}
            numbers = sorted({number for number in numbers if number in known})[:MAX_SELECTED]
        else:
            limit = data.get("limit")
            if limit is not None and (not is_whole(limit) or limit < 0):
                raise ValidationError({"limit": "Send a whole number of questions, or leave it out."})
            numbers = verification.pending(exam.slug, limit or 0)
        if numbers:
            verification.enqueue(exam.slug, numbers)
        return Response({"queued": len(numbers), "since": now_iso()}, status=202 if numbers else 200)


class ExamCheckQuestions(APIView):
    """A page of an exam's questions with their stored check (maintainers): `show` is unchecked, findings or all."""

    def get(self, request, slug):
        permissions = Permissions(request.user)
        exam = exam_for(slug, permissions)
        show = request.query_params.get("show", "unchecked")
        if show not in SHOWS:
            raise ValidationError({"show": f"Choose one of {list(SHOWS)}."})
        stored = {check.number: check for check in checks.list_checks(exam.slug)}
        rows = [
            row
            for row in questions.scan(exam.slug)
            if show == "all"
            or (show == "unchecked" and row["number"] not in stored)
            or (show == "findings" and getattr(stored.get(row["number"]), "verdict", "") in FINDINGS)
        ]
        meta, page = paginate(request, rows)
        full = questions.fetch((exam.slug, row["number"]) for row in page)
        panels = panels_for(full.values()).get(exam.slug, {})
        results = []
        for row in page:
            question = full.get((exam.slug, row["number"]))
            if question:
                check = stored.get(question.number)
                results.append(
                    {
                        "number": question.number,
                        "question": question_data(question, exam, panels, permissions),
                        "check": verification.check_data(check, question) if check else None,
                    }
                )
        return Response({**meta, "results": results, "all_numbers": [row["number"] for row in rows][:MAX_SELECTED]})

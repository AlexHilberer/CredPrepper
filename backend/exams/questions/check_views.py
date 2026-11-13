from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from exams.accounts.permissions import Permissions, require_maintainer
from exams.core.inputs import body, is_whole
from exams.questions import verification
from exams.questions.lookups import load_question
from exams.store import catalog, checks

FINDINGS = ("outdated", "answer_differs", "ambiguous")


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
        summary = {}
        for check in found:
            summary[check.verdict] = summary.get(check.verdict, 0) + 1
        return Response(
            {
                "checkable": verification.checkable(exam),
                "checked": len(found),
                "pending": max(exam.counts.get("questions", 0) - len(found), 0),
                "summary": summary,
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
        limit = body(request).get("limit")
        if limit is not None and (not is_whole(limit) or limit < 0):
            raise ValidationError({"limit": "Send a whole number of questions, or leave it out."})
        limit = limit or 0
        numbers = verification.pending(exam.slug, limit)
        if numbers:
            verification.enqueue(exam.slug, numbers)
        return Response({"queued": len(numbers)}, status=202 if numbers else 200)

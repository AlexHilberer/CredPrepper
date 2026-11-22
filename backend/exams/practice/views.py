import json
from datetime import datetime, timezone
from math import ceil, isfinite

from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from config.system_config import setting
from exams.accounts.permissions import Permissions
from exams.catalog.lookups import load_exam
from exams.catalog.serializers import NO_AREA
from exams.core.inputs import body, is_whole, whole_number
from exams.core.pagination import DEFAULT_SIZE, MAX_SIZE, number_param
from exams.practice import exam_mode, study
from exams.practice.service import is_tracking
from exams.practice.study_recording import checked_results, record_results
from exams.questions import scope
from exams.questions.lookups import exam_questions, verified_rows
from exams.store import attempts as attempt_store
from exams.store import progress as progress_store
from exams.store import questions
from exams.store import study as study_store
from exams.store.records import Attempt

FINISHED_BY = ["submitted", "time_up"]
MAX_WEIGHT = setting("exam_mode", "max_weight")
MAX_RESPONSE_CHARS = setting("progress", "max_response_chars")


def clean_response(response):
    """The answer the person gave, kept so a later visit shows it again; anything oversized is a 400."""
    if response is not None and (
        not isinstance(response, (dict, list)) or len(json.dumps(response)) > MAX_RESPONSE_CHARS
    ):
        raise ValidationError({"response": "Send the selected answer as a small JSON object or list."})
    return response


def first_unanswered(numbers, answered):
    """The first question, in exam order, that has no stored result; None when every one is answered."""
    return next((number for number in numbers if str(number) not in answered), None)


def resume_page(numbers, unanswered, size):
    """The page holding the first unanswered question (the last page when none is left)."""
    pages = max(1, ceil(len(numbers) / size))
    return pages if unanswered is None else numbers.index(unanswered) // size + 1


class ProgressAnswersView(APIView):
    def get(self, request, slug):
        load_exam(slug)
        return Response(
            progress_store.get_progress(request.user.id, slug).responses if is_tracking(request.user) else {}
        )


class ProgressView(APIView):
    def get(self, request, slug):
        load_exam(slug)
        size = number_param(request, "size", DEFAULT_SIZE)
        if size is None:
            raise ValidationError({"size": "Send a whole number."})
        size = min(max(size, 1), MAX_SIZE)
        rows = questions.scan(slug)
        if request.query_params.get("verified_only") == "1":
            rows = verified_rows(rows)
        numbers = [row["number"] for row in rows]
        saved = progress_store.get_progress(request.user.id, slug)
        results = [saved.results[str(number)] for number in numbers if str(number) in saved.results]
        unanswered = first_unanswered(numbers, saved.results)
        return Response(
            {
                "enabled": is_tracking(request.user),
                "total": len(numbers),
                "answered": len(results),
                "correct": sum(correct == possible for correct, possible in results),
                "last_number": saved.last_number,
                "resume_number": unanswered,
                "resume_page": resume_page(numbers, unanswered, size),
            }
        )

    def put(self, request, slug):
        load_exam(slug)
        data = body(request)
        number, total = whole_number(data, "number", 1), whole_number(data, "total", 1)
        correct = whole_number(data, "correct")
        if correct > total:
            raise ValidationError({"correct": "Cannot be more than total."})
        if questions.get_question(slug, number) is None:
            raise ValidationError({"number": "No such question."})
        if is_tracking(request.user):
            progress_store.record_result(
                request.user.id,
                slug,
                number,
                correct,
                total,
                clean_response(data.get("response")),
                forget_response="response" in data and data["response"] is None,
            )
            record_results(request.user, slug, "practice", [(number, study.outcome_of(correct, total), False)])
        return Response(status=204)

    def delete(self, request, slug):
        load_exam(slug)
        progress_store.delete_progress(request.user.id, slug)
        return Response(status=204)


def parse_weights(raw, exam):
    """`{area id or "none": weight}` as `{area id: weight}`, or None when no wish was given."""
    if raw is None:
        return None
    allowed = {str(area["id"]): area["id"] for area in exam.areas} | {NO_AREA: 0}
    if not isinstance(raw, dict) or any(key not in allowed for key in raw):
        raise ValidationError({"weights": f"Use an object keyed by area ids {sorted(allowed)}."})
    if any(
        type(value) not in (int, float) or not isfinite(value) or not 0 <= value <= MAX_WEIGHT for value in raw.values()
    ) or not any(raw.values()):
        raise ValidationError({"weights": f"Weights must be numbers from 0 to {MAX_WEIGHT}, and at least one above 0."})
    return {allowed[key]: value for key, value in raw.items()}


def narrowed_rows(user, slug, wanted, rows):
    """The rows an exam may draw from: all, or those matching the person's `scope` ({tag, marked, memory} lists)."""
    if wanted is None:
        return rows
    if not isinstance(wanted, dict) or any(
        not isinstance(wanted.get(name, []), list) for name in ("tag", "marked", "memory")
    ):
        raise ValidationError({"scope": "Send an object with lists named tag, marked and memory."})
    tags, marked, memory = scope.checked(wanted.get("tag", []), wanted.get("marked", []), wanted.get("memory", []))
    if not scope.is_personal(tags, marked, memory):
        return rows
    return scope.narrow(rows, study_store.get_study(user.id, slug), tags, marked, memory)


class ExamStartView(APIView):
    def post(self, request, slug):
        exam = load_exam(slug)
        data = body(request)
        rows = narrowed_rows(request.user, slug, data.get("scope"), questions.scan(slug))
        available = len(verified_rows(rows))
        if available == 0:
            raise ValidationError({"scope": "No verified question matches."})
        count = data.get("count", min(exam_mode.DEFAULT_COUNT, available))
        if not is_whole(count) or not 1 <= count <= available:
            raise ValidationError({"count": f"Choose a whole number from 1 to {available}."})
        numbers, groups = exam_mode.build_exam(rows, count, parse_weights(data.get("weights"), exam))
        found = exam_questions(exam, numbers, Permissions(request.user))
        return Response(
            {
                "questions": [found[number] for number in numbers],
                "groups": groups,
                "pass_percent": exam_mode.PASS_PERCENT,
            }
        )


def attempt_data(attempt):
    return {
        "id": attempt.id,
        "taken_at": attempt.taken_at,
        "points": attempt.points,
        "max_points": attempt.max_points,
        "percent": attempt.points * 100 // attempt.max_points,
        "passed": exam_mode.is_passed(attempt.points, attempt.max_points),
        "questions": attempt.questions,
        "time_limit": attempt.time_limit,
        "time_used": attempt.time_used,
        "finished_by": attempt.finished_by,
    }


class AttemptListView(APIView):
    def get(self, request, slug):
        load_exam(slug)
        return Response([attempt_data(attempt) for attempt in attempt_store.list_attempts(request.user.id, slug)])

    def post(self, request, slug):
        load_exam(slug)
        data = body(request)
        max_points, questions_count = whole_number(data, "max_points", 1), whole_number(data, "questions", 1)
        points, time_limit, time_used = (
            whole_number(data, "points"),
            whole_number(data, "time_limit"),
            whole_number(data, "time_used"),
        )
        if points > max_points:
            raise ValidationError({"points": "Cannot be more than max_points."})
        if data.get("finished_by") not in FINISHED_BY:
            raise ValidationError({"finished_by": f"Choose one of {FINISHED_BY}."})
        results = checked_results(slug, data) if data.get("results") is not None else []
        if not is_tracking(request.user):
            return Response(status=204)
        moment = datetime.now(timezone.utc)
        attempt = Attempt(
            user=request.user.id,
            exam=slug,
            id=moment.strftime("%Y%m%d%H%M%S%f"),
            taken_at=moment.isoformat(),
            points=points,
            max_points=max_points,
            questions=questions_count,
            time_limit=time_limit,
            time_used=time_used,
            finished_by=data["finished_by"],
        )
        attempt_store.save_attempt(attempt)
        record_results(request.user, slug, "exam", results)
        return Response(attempt_data(attempt), status=201)

    def delete(self, request, slug):
        load_exam(slug)
        attempt_store.delete_attempts(request.user.id, slug)
        return Response(status=204)


class AttemptDetailView(APIView):
    def delete(self, request, slug, attempt_id):
        load_exam(slug)
        attempt_store.delete_attempt(request.user.id, slug, attempt_id)
        return Response(status=204)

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
from exams.core.inputs import body, is_whole
from exams.core.pagination import DEFAULT_SIZE, MAX_SIZE
from exams.practice import exam_mode
from exams.practice.service import is_tracking
from exams.questions.lookups import panels_of
from exams.questions.serializers import question_data
from exams.store import attempts as attempt_store
from exams.store import progress as progress_store
from exams.store import questions
from exams.store.records import STATUS_VERIFIED, Attempt

FINISHED_BY = ["submitted", "time_up"]
MAX_WEIGHT = setting("exam_mode", "max_weight")
MAX_RESPONSE_CHARS = setting("progress", "max_response_chars")


def whole_number(data, name, minimum=0):
    value = data.get(name)
    if not is_whole(value) or value < minimum:
        raise ValidationError({name: f"Send a whole number of at least {minimum}."})
    return value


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
        try:
            size = min(max(int(request.query_params.get("size", DEFAULT_SIZE)), 1), MAX_SIZE)
        except ValueError as error:
            raise ValidationError({"size": "Send a whole number."}) from error
        rows = questions.scan(slug)
        if request.query_params.get("verified_only") == "1":
            rows = [row for row in rows if row["status"] == STATUS_VERIFIED]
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


class ExamStartView(APIView):
    def post(self, request, slug):
        exam = load_exam(slug)
        data = body(request)
        rows = questions.scan(slug)
        available = sum(row["status"] == STATUS_VERIFIED for row in rows)
        count = data.get("count", min(exam_mode.DEFAULT_COUNT, available))
        if not is_whole(count) or not 1 <= count <= available:
            raise ValidationError({"count": f"Choose a whole number from 1 to {available}."})
        numbers, groups = exam_mode.build_exam(rows, count, parse_weights(data.get("weights"), exam))
        full = questions.fetch((slug, number) for number in numbers)
        panels, permissions = panels_of(slug, full.values()), Permissions(request.user)
        return Response(
            {
                "questions": [question_data(full[(slug, number)], exam, panels, permissions) for number in numbers],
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

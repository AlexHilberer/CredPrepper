from datetime import datetime, timezone
from math import ceil

from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from . import exam_mode
from .pagination import DEFAULT_SIZE, MAX_SIZE
from .permissions import Permissions
from .preferences import preferences_of
from .question_views import panels_of
from .serializers import NO_AREA, question_data
from .store import attempts as attempt_store, progress as progress_store, questions
from .store.records import STATUS_VERIFIED, Attempt, now_iso
from .views import load_exam

FINISHED_BY = ["submitted", "time_up"]


def is_tracking(user):
    return preferences_of(user)["track_progress"]


def whole_number(data, name, minimum=0):
    value = data.get(name)
    if type(value) is not int or value < minimum:
        raise ValidationError({name: f"Send a whole number of at least {minimum}."})
    return value


def resume_page(numbers, last_number, size):
    """The page holding the first question after the one answered last (the last page when none is left)."""
    pages = max(1, ceil(len(numbers) / size))
    after = next((index for index, number in enumerate(numbers) if number > last_number), None)
    return pages if after is None else after // size + 1


class ProgressView(APIView):
    """The signed-in user's own progress in one exam."""

    def get(self, request, slug):
        load_exam(slug)
        try:
            size = min(max(int(request.query_params.get("size", DEFAULT_SIZE)), 1), MAX_SIZE)
        except ValueError:
            raise ValidationError({"size": "Send a whole number."})
        rows = questions.scan(slug)
        if request.query_params.get("verified_only") == "1":
            rows = [row for row in rows if row["status"] == STATUS_VERIFIED]
        numbers = [row["number"] for row in rows]
        saved = progress_store.get_progress(request.user.id, slug)
        results = [saved.results[str(number)] for number in numbers if str(number) in saved.results]
        return Response({
            "enabled": is_tracking(request.user), "total": len(numbers), "answered": len(results),
            "correct": sum(correct == possible for correct, possible in results),
            "last_number": saved.last_number, "resume_page": resume_page(numbers, saved.last_number, size),
        })

    def put(self, request, slug):
        load_exam(slug)
        data = request.data if isinstance(request.data, dict) else {}
        number, total = whole_number(data, "number", 1), whole_number(data, "total", 1)
        correct = whole_number(data, "correct")
        if correct > total:
            raise ValidationError({"correct": "Cannot be more than total."})
        if questions.get_question(slug, number) is None:
            raise ValidationError({"number": "No such question."})
        if is_tracking(request.user):
            saved = progress_store.get_progress(request.user.id, slug)
            saved.results[str(number)] = [correct, total]
            saved.last_number, saved.updated_at = number, now_iso()
            progress_store.save_progress(saved)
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
    if any(type(value) not in (int, float) or value < 0 for value in raw.values()) or not any(raw.values()):
        raise ValidationError({"weights": "Weights must be numbers of at least 0, and at least one above 0."})
    return {allowed[key]: value for key, value in raw.items()}


class ExamStartView(APIView):
    """Compose a new exam from the verified questions of an exam."""

    def post(self, request, slug):
        exam = load_exam(slug)
        data = request.data if isinstance(request.data, dict) else {}
        rows = questions.scan(slug)
        available = sum(row["status"] == STATUS_VERIFIED for row in rows)
        count = data.get("count", min(exam_mode.DEFAULT_COUNT, available))
        if type(count) is not int or not 1 <= count <= available:
            raise ValidationError({"count": f"Choose a whole number from 1 to {available}."})
        numbers, groups = exam_mode.build_exam(rows, count, parse_weights(data.get("weights"), exam))
        full = questions.fetch((slug, number) for number in numbers)
        panels, permissions = panels_of(slug), Permissions(request.user)
        return Response({
            "questions": [question_data(full[(slug, number)], exam, panels, permissions) for number in numbers],
            "groups": groups, "pass_percent": exam_mode.PASS_PERCENT,
        })


def attempt_data(attempt):
    return {
        "id": attempt.id, "taken_at": attempt.taken_at, "points": attempt.points, "max_points": attempt.max_points,
        "percent": round(attempt.points * 100 / attempt.max_points), "passed": exam_mode.is_passed(attempt.points, attempt.max_points),
        "questions": attempt.questions, "time_limit": attempt.time_limit, "time_used": attempt.time_used, "finished_by": attempt.finished_by,
    }


class AttemptListView(APIView):
    """The signed-in user's saved exam attempts."""

    def get(self, request, slug):
        load_exam(slug)
        return Response([attempt_data(attempt) for attempt in attempt_store.list_attempts(request.user.id, slug)])

    def post(self, request, slug):
        load_exam(slug)
        data = request.data if isinstance(request.data, dict) else {}
        max_points, questions_count = whole_number(data, "max_points", 1), whole_number(data, "questions", 1)
        points, time_limit, time_used = whole_number(data, "points"), whole_number(data, "time_limit"), whole_number(data, "time_used")
        if points > max_points:
            raise ValidationError({"points": "Cannot be more than max_points."})
        if data.get("finished_by") not in FINISHED_BY:
            raise ValidationError({"finished_by": f"Choose one of {FINISHED_BY}."})
        if not is_tracking(request.user):
            return Response(status=204)
        moment = datetime.now(timezone.utc)
        attempt = Attempt(
            user=request.user.id, exam=slug, id=moment.strftime("%Y%m%d%H%M%S%f"), taken_at=moment.isoformat(), points=points,
            max_points=max_points, questions=questions_count, time_limit=time_limit, time_used=time_used, finished_by=data["finished_by"],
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

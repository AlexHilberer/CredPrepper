from math import ceil

from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .pagination import DEFAULT_SIZE, MAX_SIZE
from .preferences import preferences_of
from .store import progress as progress_store, questions
from .store.records import STATUS_VERIFIED, now_iso
from .views import load_exam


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

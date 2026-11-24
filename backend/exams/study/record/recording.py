from rest_framework.exceptions import ValidationError

from exams.core.inputs import whole_number
from exams.store import questions
from exams.store import study as study_store
from exams.study.record import memory
from exams.study.service import is_tracking

MAX_RESULTS = 1000


def mode_of(value, required=True):
    if value in memory.MODES:
        return value
    if value in (None, "") and not required:
        return None
    raise ValidationError({"mode": f"Send one of {', '.join(memory.MODES)}."})


def known_numbers(slug, numbers):
    """The numbers that are questions of the exam (one point read for one number, else one scan)."""
    if len(numbers) == 1:
        return set(numbers) if questions.get_question(slug, numbers[0]) else set()
    return {row["number"] for row in questions.scan(slug)} & set(numbers)


def checked_results(slug, data):
    items = data.get("results")
    if not isinstance(items, list) or not 0 < len(items) <= MAX_RESULTS:
        raise ValidationError({"results": f"Send between 1 and {MAX_RESULTS} results."})
    results = []
    for item in items:
        if not isinstance(item, dict):
            raise ValidationError({"results": "Every result is an object."})
        number, total = whole_number(item, "number", 1), whole_number(item, "total", 1)
        correct = whole_number(item, "correct")
        if correct > total:
            raise ValidationError({"correct": "Cannot be more than total."})
        results.append((number, memory.outcome_of(correct, total), bool(item.get("replace"))))
    missing = {number for number, _, _ in results} - known_numbers(slug, [number for number, _, _ in results])
    if missing:
        raise ValidationError({"number": f"No such question: {min(missing)}."})
    return results


def record_results(user, slug, mode, results):
    """Store checked results in the person's record; nothing is stored while they do not keep progress."""
    if not results or not is_tracking(user, mode):
        return

    def change(saved):
        for number, outcome, replace in results:
            memory.record(saved, mode, number, outcome, replace)

    study_store.modify_study(user.id, slug, change)

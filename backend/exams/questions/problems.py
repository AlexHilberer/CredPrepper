from rest_framework.exceptions import ValidationError

from exams.questions.params import choice

PROBLEM_LABELS = {"no_area": "No area", "reveal_only": "Reveal only"}


def accepted_ids(accepted):
    return {item for item in (accepted or "").split(",") if item}


def problems_of(row):
    """The problems of a question (a light row with `area_id`, `type` and `accepted`), each marked accepted or open."""
    present = [
        problem
        for problem, is_present in (("no_area", row["area_id"] == 0), ("reveal_only", row["type"] == "answer_reveal"))
        if is_present
    ]
    accepted = accepted_ids(row.get("accepted"))
    return [{"id": problem, "label": PROBLEM_LABELS[problem], "accepted": problem in accepted} for problem in present]


def question_row(question):
    return {"area_id": question.area_id, "type": question.type, "accepted": question.accepted}


STATES = ("open", "accepted", "all")


def matches_filter(problem, kind, state):
    """Whether one problem of a question is of `kind` (any when empty) and open, accepted or either (`state`)."""
    return (not kind or problem["id"] == kind) and (state == "all" or problem["accepted"] == (state == "accepted"))


def problem_filter(request):
    """(problem, state) asked for with `?problem=` (any when empty) and `?state=`."""
    problem = request.query_params.get("problem", "")
    if problem and problem not in PROBLEM_LABELS:
        raise ValidationError({"problem": f"Choose one of {list(PROBLEM_LABELS)}."})
    return problem, choice(request, "state", STATES, "open")

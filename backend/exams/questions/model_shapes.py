"""The six question shapes the model is asked to produce, and the check that what it produced is a valid question."""

from exams.ai.prompt_text import prompt
from exams.ai.schema import STR, array_of, strict
from exams.questions.question_validation import VALIDATORS, Errors
from exams.questions.schema import check_question, to_internal, v2_path
from exams.questions.schema.strict import compact

LAYOUT = {"type": "string", "enum": ["rows", "code", "prose"]}


def question_shape(kind, extra):
    """The strict shape of one question type: every field present (empty when it does not apply), `type` fixed."""
    return strict({"type": {"type": "string", "enum": [kind]}, "text": STR, "explanation": STR, **extra})


QUESTION_SHAPES = {
    "choice": question_shape("choice", {"choices": array_of(strict({"text": STR, "correct": {"type": "boolean"}}))}),
    "dropdown": question_shape(
        "dropdown",
        {
            "layout": LAYOUT,
            "template": STR,
            "blanks": array_of(strict({"id": STR, "label": STR, "options": array_of(STR), "correct": STR})),
        },
    ),
    "matching": question_shape(
        "matching",
        {
            "reuse": {"type": "boolean"},
            "layout": LAYOUT,
            "template": STR,
            "items": array_of(STR),
            "targets": array_of(strict({"id": STR, "label": STR, "correct": STR})),
        },
    ),
    "ordering": question_shape("ordering", {"steps": array_of(STR), "distractors": array_of(STR)}),
    "statements": question_shape(
        "statements", {"columns": array_of(STR), "statements": array_of(strict({"text": STR, "correct": STR}))}
    ),
    "reveal": question_shape("reveal", {"answer": STR}),
}


CONVERT_SCHEMA = strict(
    {
        "question": {"anyOf": list(QUESTION_SHAPES.values())},
        "keep_images": array_of({"type": "integer"}),
        "notes": array_of(STR),
    }
)


CONVERT_SYSTEM = prompt("convert_system")


def problems_of(result):
    """{path in the question format: message} for what is wrong with the model's answer; empty when it
    is a valid question.
    """
    question = compact(result["question"])
    shape = check_question(question)
    if shape:
        return shape
    converted = to_internal(question)
    errors = Errors()
    if not converted["stem"].strip():
        errors.add("stem", "The question text is empty.")
    if converted["type"] == "answer_reveal" and not converted["answer_text"].strip():
        errors.add("answer_text", "The answer is empty.")
    VALIDATORS[converted["type"]](converted["payload"], errors)
    return {v2_path(question["type"], path): message for path, message in errors.messages.items()}

"""The six question shapes the model is asked to produce, and the check that what it produced is a valid question."""

from exams.ai.prompt_text import prompt
from exams.ai.schema import STR, array_of, strict
from exams.questions.question_validation import VALIDATORS, Errors
from exams.questions.schema import check_question, to_internal, v2_path
from exams.questions.schema.check import SPEC
from exams.questions.schema.strict import compact

# the model's name for the check spec's field kinds
SCALARS = {"str": STR, "bool": {"type": "boolean"}, "strs": array_of(STR)}


def json_schema_of(spec):
    if isinstance(spec, str):
        return SCALARS[spec]
    if spec[0] == "enum":
        return {"type": "string", "enum": list(spec[1])}
    return array_of(strict({name: json_schema_of(inner) for name, inner in spec[1].items()}))


def question_shape(kind, fields):
    """The strict shape of one question type: every field present (empty when it does not apply), `type` fixed."""
    return strict(
        {
            "type": {"type": "string", "enum": [kind]},
            "text": STR,
            "explanation": STR,
            **{name: json_schema_of(spec) for name, spec in fields.items()},
        }
    )


QUESTION_SHAPES = {kind: question_shape(kind, fields) for kind, fields in SPEC.items()}


CONVERT_SCHEMA = strict(
    {
        "question": {"anyOf": list(QUESTION_SHAPES.values())},
        "keep_images": array_of({"type": "integer"}),
        "notes": array_of(STR),
    }
)


CONVERT_SYSTEM = prompt("convert_system")


def shape_problems(result):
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

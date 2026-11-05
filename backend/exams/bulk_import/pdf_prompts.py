"""The strict JSON schemas of the PDF pipeline and its prompts (as tuned in the spike,
docs/bulk-upload.md section 14b).
"""

from .prompt_text import prompt

STR = {"type": "string"}


def array_of(item):
    return {"type": "array", "items": item}


def strict(properties):
    return {"type": "object", "additionalProperties": False, "required": list(properties), "properties": properties}


WINDOW_ITEM = strict(
    {
        "kind": {"type": "string", "enum": ["question", "panel", "noise"]},
        "number": {"type": ["integer", "null"]},
        "title": STR,
        "case_study": STR,
        "boilerplate": STR,
        "stem": STR,
        "options": array_of(strict({"label": STR, "text": STR})),
        "answer_site": STR,
        "answer_community": STR,
        "community_share": {"type": ["number", "null"]},
        "explanation": STR,
        "topic": STR,
        "question_type": {
            "type": "string",
            "enum": [
                "multiple_choice",
                "dropdown",
                "drag_drop",
                "statements",
                "hotspot",
                "case_study",
                "scenario",
                "other",
            ],
        },
        "completeness": {"type": "string", "enum": ["complete", "starts_before", "cut_after", "both"]},
        "pages": array_of({"type": "integer"}),
        "figures": array_of(
            strict(
                {
                    "page": {"type": "integer"},
                    "box": array_of({"type": "number"}),
                    "role": {"type": "string", "enum": ["exhibit", "answer", "other"]},
                }
            )
        ),
        "confidence": {"type": "number"},
        "issues": array_of(STR),
    }
)
WINDOW_SCHEMA = strict({"items": array_of(WINDOW_ITEM)})

ANSWER_SCHEMA = strict(
    {
        "found": {"type": "boolean"},
        "needs_more_pages": {"type": "boolean"},
        "needs_earlier_pages": {"type": "boolean"},
        "answer_site": STR,
        "answer_community": STR,
        "community_share": {"type": ["number", "null"]},
        "explanation": STR,
        "pages": array_of({"type": "integer"}),
    }
)

LAYOUT = {"type": "string", "enum": ["rows", "code", "prose"]}


def question_shape(kind, extra):
    """The strict shape of one question type: every field present (empty when it does not apply), `type` fixed."""
    return strict({"type": {"type": "string", "enum": [kind]}, "text": STR, "explanation": STR, **extra})


# One shape per type of the public question format (docs/question-schema.md); the model picks exactly one.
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


# The texts are files (prompts/*.md); the examples follow the system prompt on a new line.
EXTRACT_SYSTEM = prompt("extract_system")
EXTRACT_SHOTS = "\n" + prompt("extract_examples")
CONVERT_SYSTEM = prompt("convert_system")
ANSWER_SYSTEM = prompt("answer_lookup_system")

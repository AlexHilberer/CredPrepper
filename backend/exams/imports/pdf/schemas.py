"""The strict JSON schemas of the PDF pipeline and its prompts (as tuned in the spike,
docs/bulk-upload.md section 14b).
"""

from exams.ai.prompt_text import prompt
from exams.ai.schema import STR, array_of, strict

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


# One shape per type of the public question format (docs/question-schema.md); the model picks exactly one.


# The texts are files (prompts/*.md); the examples follow the system prompt on a new line.
EXTRACT_SYSTEM = prompt("extract_system")
EXTRACT_SHOTS = "\n" + prompt("extract_examples")
ANSWER_SYSTEM = prompt("answer_lookup_system")

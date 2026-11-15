"""The public question format v2: types, their fields and how they map to the internal types
(backend/exams/questions/schema/README.md).
"""

import re

FORMAT = "certprepper-questions/v2"
INTERNAL_TYPE = {
    "choice": "multiple_choice",
    "dropdown": "dropdown",
    "matching": "drag_drop",
    "ordering": "drag_drop",
    "statements": "statements",
    "reveal": "answer_reveal",
}
TYPES = tuple(INTERNAL_TYPE)
LAYOUTS = ("rows", "code", "prose")
DEFAULT_COLUMNS = ["Yes", "No"]
PLACEHOLDER = re.compile(r"\{\{([^{}]+)\}\}")

COMMON = {"type", "text", "area", "case_study", "explanation", "source_url", "source_number", "retired", "notes"}
REQUIRED = {
    "choice": ("choices",),
    "dropdown": ("blanks",),
    "matching": ("items", "targets"),
    "ordering": ("steps",),
    "statements": ("statements",),
    "reveal": ("answer",),
}


def choice_labels(count):
    return [chr(ord("A") + index) for index in range(count)]

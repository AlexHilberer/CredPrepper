"""A question reduced to what matters (ids and pool order ignored), to check that a conversion lost nothing."""

from exams.questions.schema.convert import from_internal
from exams.questions.schema.fields import DEFAULT_COLUMNS, PLACEHOLDER


def numbered(template, ids):
    """The template with each placeholder replaced by its position, so ids may differ."""
    position = {identifier: index for index, identifier in enumerate(ids)}
    return PLACEHOLDER.sub(lambda match: "{{%s}}" % position.get(match.group(1), match.group(1)), template or "")


def canonical(type_, stem, explanation, answer_text, payload):
    question = from_internal(type_, stem, explanation, answer_text, payload)
    kind = question["type"]
    head = (question["text"].strip(), question.get("explanation", "").strip())
    layout, template = question.get("layout", ""), question.get("template", "")
    if kind == "choice":
        choices = question["choices"]
        return (
            "choice",
            *head,
            tuple(choice["text"] for choice in choices),
            tuple(sorted(choice["text"] for choice in choices if choice.get("correct"))),
        )
    if kind == "dropdown":
        blanks = question["blanks"]
        return (
            "dropdown",
            *head,
            tuple((blank.get("label", ""), tuple(blank["options"]), blank["correct"]) for blank in blanks),
            numbered(template, [blank.get("id") for blank in blanks]),
            layout,
        )
    if kind == "ordering":
        steps = question["steps"]
        return ("ordering", *head, tuple(steps), tuple(sorted([*steps, *question.get("distractors", [])])))
    if kind == "matching":
        targets = question["targets"]
        return (
            "matching",
            *head,
            tuple(sorted(question["items"])),
            tuple((target.get("label", ""), target["correct"]) for target in targets),
            bool(question.get("reuse")),
            numbered(template, [target.get("id") for target in targets]),
            layout,
        )
    if kind == "statements":
        return (
            "statements",
            *head,
            tuple(question.get("columns", DEFAULT_COLUMNS)),
            tuple((item["text"], item["correct"]) for item in question["statements"]),
        )
    return ("reveal", *head, question["answer"].strip())

import re

from rest_framework.exceptions import ValidationError

from .models import ContextPanel, Question

ID_PATTERN = re.compile(r"^[a-z0-9_]+$")
PLACEHOLDER = re.compile(r"\{\{([^}]+)\}\}")
MAX_LONG_TEXT = 20_000
MAX_SHORT_TEXT = 2_000
MAX_CHOICES = 26
DEFAULT_COLUMNS = ["Yes", "No"]
TEMPLATE_MODES = ["code", "prose"]
EMPTY_PAYLOAD = {
    "choices": [], "answers": [], "blanks": [], "statements": [], "columns": [],
    "slots": [], "items": [], "template": "", "templateMode": "", "reuse": False,
}


def field(item, key):
    return item.get(key) if isinstance(item, dict) else None


def is_id(value):
    return isinstance(value, int) and not isinstance(value, bool)


class Errors:
    """Collects messages keyed by field path, keeping the first message per path."""

    def __init__(self):
        self.messages = {}

    def add(self, path, message):
        self.messages.setdefault(path, message)

    def text(self, value, path, required=True, limit=MAX_SHORT_TEXT):
        if not isinstance(value, str):
            self.add(path, "Must be text.")
            return ""
        if required and not value.strip():
            self.add(path, "This field is required.")
        if len(value) > limit:
            self.add(path, f"Use at most {limit} characters.")
        return value

    def items(self, value, path, minimum):
        if not isinstance(value, list):
            self.add(path, "Must be a list.")
            return []
        if len(value) < minimum:
            self.add(path, f"Add at least {minimum}.")
        return value

    def unique_id(self, value, path, seen):
        if not isinstance(value, str) or not ID_PATTERN.match(value) or value in seen:
            self.add(path, "Use a unique id made of lowercase letters, digits and _.")
        seen.append(value)
        return value


def template_placeholders(errors, payload, ids):
    """Validate an optional template; returns its text, mode and the ids it uses."""
    template = errors.text(payload.get("template") or "", "payload.template", required=False, limit=MAX_LONG_TEXT)
    if not template.strip():
        return "", "", set()
    mode = payload.get("templateMode")
    if mode not in TEMPLATE_MODES:
        errors.add("payload.templateMode", "Choose code or prose.")
    found = PLACEHOLDER.findall(template)
    if len(found) != len(set(found)) or not set(found) <= set(ids):
        errors.add("payload.template", "Every {{placeholder}} must match a defined id and appear once.")
    return template, mode, set(found)


def validate_multiple_choice(payload, errors):
    choices = errors.items(payload.get("choices"), "payload.choices", 2)
    if len(choices) > MAX_CHOICES:
        errors.add("payload.choices", f"Use at most {MAX_CHOICES} choices.")
    labels = [chr(ord("A") + index) for index in range(min(len(choices), MAX_CHOICES))]
    normalized = [
        {"label": label, "text": errors.text(field(choice, "text"), f"payload.choices.{index}.text")}
        for index, (label, choice) in enumerate(zip(labels, choices))
    ]
    answers = errors.items(payload.get("answers"), "payload.answers", 1)
    if len(set(answers)) != len(answers) or not set(answers) <= set(labels):
        errors.add("payload.answers", "Answers must be distinct choice labels.")
    return {"choices": normalized, "answers": sorted(set(answers) & set(labels))}


def validate_dropdown(payload, errors):
    ids, normalized = [], []
    for index, blank in enumerate(errors.items(payload.get("blanks"), "payload.blanks", 1)):
        path = f"payload.blanks.{index}"
        blank_id = errors.unique_id(field(blank, "id"), f"{path}.id", ids)
        options = [errors.text(option, f"{path}.options.{position}") for position, option in enumerate(errors.items(field(blank, "options"), f"{path}.options", 2))]
        if len(set(options)) != len(options):
            errors.add(f"{path}.options", "Options must be distinct.")
        if field(blank, "answer") not in options:
            errors.add(f"{path}.answer", "Pick the correct option.")
        label = errors.text(field(blank, "label") or "", f"{path}.label", required=False)
        normalized.append({"id": blank_id, "label": label, "options": options, "answer": field(blank, "answer")})
    template, mode, used = template_placeholders(errors, payload, ids)
    if template and used != set(ids):
        errors.add("payload.template", "Every dropdown must appear in the template exactly once.")
    if not template:
        for index, blank in enumerate(normalized):
            if not blank["label"].strip():
                errors.add(f"payload.blanks.{index}.label", "Add a label, or place the dropdown in a template.")
    return {"blanks": normalized, "template": template, "templateMode": mode}


def validate_drag_drop(payload, errors):
    items = [errors.text(item, f"payload.items.{index}") for index, item in enumerate(errors.items(payload.get("items"), "payload.items", 2))]
    if len(set(items)) != len(items):
        errors.add("payload.items", "Items must be distinct.")
    reuse = bool(payload.get("reuse"))
    ids, normalized = [], []
    for index, slot in enumerate(errors.items(payload.get("slots"), "payload.slots", 1)):
        path = f"payload.slots.{index}"
        slot_id = errors.unique_id(field(slot, "id"), f"{path}.id", ids)
        if field(slot, "answer") not in items:
            errors.add(f"{path}.answer", "Pick one of the items.")
        label = errors.text(field(slot, "label") or "", f"{path}.label", required=False)
        normalized.append({"id": slot_id, "label": label, "answer": field(slot, "answer"), "group": "", "index": index})
    answers = [slot["answer"] for slot in normalized]
    if not reuse and len(set(answers)) != len(answers):
        errors.add("payload.slots", "Each item can be used only once unless reuse is allowed.")
    template, mode, used = template_placeholders(errors, payload, ids)
    for index, slot in enumerate(normalized):
        if slot["id"] not in used and not slot["label"].strip():
            errors.add(f"payload.slots.{index}.label", "Add a label, or place the target in a template.")
    return {"items": items, "slots": normalized, "reuse": reuse, "template": template, "templateMode": mode}


def validate_statements(payload, errors):
    columns = payload.get("columns") or DEFAULT_COLUMNS
    columns = [errors.text(column, f"payload.columns.{index}") for index, column in enumerate(errors.items(columns, "payload.columns", 2))]
    if len(set(columns)) != len(columns):
        errors.add("payload.columns", "Columns must be distinct.")
    statements = []
    for index, statement in enumerate(errors.items(payload.get("statements"), "payload.statements", 1)):
        text = errors.text(field(statement, "text"), f"payload.statements.{index}.text")
        if field(statement, "answer") not in columns:
            errors.add(f"payload.statements.{index}.answer", "Pick one of the columns.")
        statements.append({"text": text, "answer": field(statement, "answer")})
    return {"columns": columns, "statements": statements}


VALIDATORS = {
    Question.Type.MULTIPLE_CHOICE: validate_multiple_choice,
    Question.Type.DROPDOWN: validate_dropdown,
    Question.Type.DRAG_DROP: validate_drag_drop,
    Question.Type.STATEMENTS: validate_statements,
    Question.Type.ANSWER_REVEAL: lambda payload, errors: {},
}


def validate_panel(exam, data, errors):
    panel_id, new_panel = data.get("panel_id"), data.get("new_panel")
    if panel_id is not None and new_panel:
        errors.add("panel_id", "Pick an existing case study or scenario, or write a new one, not both.")
    if panel_id is not None:
        panel = exam.panels.filter(pk=panel_id).first() if is_id(panel_id) else None
        if panel is None:
            errors.add("panel_id", "Choose a case study or scenario of this exam.")
        return panel, None
    if not new_panel:
        return None, None
    if field(new_panel, "kind") not in ContextPanel.Kind.values:
        errors.add("new_panel.kind", "Choose case study or scenario.")
    return None, {
        "kind": field(new_panel, "kind"),
        "title": errors.text(field(new_panel, "title"), "new_panel.title", limit=255),
        "markdown": errors.text(field(new_panel, "markdown"), "new_panel.markdown", limit=MAX_LONG_TEXT * 5),
    }


def validate_submission(exam, data):
    """Check a submitted question against the rules of its type and return clean values."""
    if not isinstance(data, dict):
        raise ValidationError({"non_field_errors": "Send a JSON object."})
    errors = Errors()
    question_type = data.get("type")
    if question_type not in Question.Type.values:
        errors.add("type", f"Choose one of {Question.Type.values}.")
    area_id = data.get("area_id")
    area = exam.areas.filter(pk=area_id).first() if is_id(area_id) else None
    if area is None:
        errors.add("area_id", "Choose one of this exam's areas.")
    panel, new_panel = validate_panel(exam, data, errors)
    payload = data.get("payload") or {}
    if not isinstance(payload, dict):
        errors.add("payload", "Must be an object.")
        payload = {}
    cleaned = {
        "type": question_type,
        "area": area,
        "stem": errors.text(data.get("stem"), "stem", limit=MAX_LONG_TEXT),
        "explanation": errors.text(data.get("explanation") or "", "explanation", required=False, limit=MAX_LONG_TEXT),
        "answer_text": errors.text(data.get("answer_text") or "", "answer_text", required=question_type == Question.Type.ANSWER_REVEAL, limit=MAX_LONG_TEXT),
        "panel": panel,
        "new_panel": new_panel,
    }
    if question_type in VALIDATORS:
        cleaned["payload"] = {**EMPTY_PAYLOAD, **VALIDATORS[question_type](payload, errors)}
    if errors.messages:
        raise ValidationError(errors.messages)
    return cleaned

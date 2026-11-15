import re

from rest_framework.exceptions import ValidationError

from exams.core.inputs import is_whole
from exams.questions.schema.fields import DEFAULT_COLUMNS, PLACEHOLDER, choice_labels
from exams.store.records import PANEL_KINDS, QUESTION_TYPES

ID_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+$")
MAX_LONG_TEXT = 20_000
MAX_SHORT_TEXT = 2_000
MAX_OPTION_TEXT = 500
MAX_CHOICES = 26
MAX_ENTRIES = 30
MAX_OPTIONS = 12
MAX_ID = 50
MAX_PANEL_TITLE = 255
MAX_PANEL_TEXT = MAX_LONG_TEXT * 5
TEMPLATE_MODES = ["code", "prose"]
EMPTY_PAYLOAD = {
    "choices": [],
    "answers": [],
    "blanks": [],
    "statements": [],
    "columns": [],
    "slots": [],
    "items": [],
    "template": "",
    "templateMode": "",
    "reuse": False,
}


def field(item, key):
    return item.get(key) if isinstance(item, dict) else None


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

    def items(self, value, path, minimum, maximum=MAX_ENTRIES):
        if not isinstance(value, list):
            self.add(path, "Must be a list.")
            return []
        if len(value) < minimum:
            self.add(path, f"Add at least {minimum}.")
        if len(value) > maximum:
            self.add(path, f"Use at most {maximum}.")
            return value[:maximum]
        return value

    def unique_id(self, value, path, seen):
        if not isinstance(value, str) or not ID_PATTERN.match(value) or len(value) > MAX_ID or value in seen:
            self.add(path, f"Use a unique id of at most {MAX_ID} letters, digits, _, . or -.")
        if isinstance(value, str):
            seen.append(value)
        return value


def template_placeholders(errors, payload, ids):
    template = errors.text(payload.get("template") or "", "payload.template", required=False, limit=MAX_LONG_TEXT)
    if not template.strip():
        return "", "", set()
    mode = payload.get("templateMode")
    if mode not in TEMPLATE_MODES:
        errors.add("payload.templateMode", "Choose code or prose.")
    found = [name for name in PLACEHOLDER.findall(template) if name in ids]  # other {{...}} is literal code text
    if len(found) != len(set(found)):
        errors.add("payload.template", "Every defined {{placeholder}} must appear only once.")
    return template, mode, set(found)


def validate_multiple_choice(payload, errors):
    choices = errors.items(payload.get("choices"), "payload.choices", 2, MAX_CHOICES)
    labels = choice_labels(len(choices))
    normalized = [
        {"label": label, "text": errors.text(field(choice, "text"), f"payload.choices.{index}.text")}
        for index, (label, choice) in enumerate(zip(labels, choices))
    ]
    answers = errors.items(payload.get("answers"), "payload.answers", 1)
    texts = {answer for answer in answers if isinstance(answer, str)}
    if len(texts) != len(answers) or not texts <= set(labels):
        errors.add("payload.answers", "Answers must be distinct choice labels.")
    return {"choices": normalized, "answers": sorted(texts & set(labels))}


def entries(errors, payload, name, ids):
    """(index, path, entry, id, label) of each blank or slot; the ids are collected in `ids`."""
    for index, entry in enumerate(errors.items(payload.get(name), f"payload.{name}", 1)):
        path = f"payload.{name}.{index}"
        entry_id = errors.unique_id(field(entry, "id"), f"{path}.id", ids)
        yield index, path, entry, entry_id, errors.text(field(entry, "label") or "", f"{path}.label", required=False)


def validate_dropdown(payload, errors):
    ids, normalized = [], []
    for _, path, blank, blank_id, label in entries(errors, payload, "blanks", ids):
        options = [
            errors.text(option, f"{path}.options.{position}", limit=MAX_OPTION_TEXT)
            for position, option in enumerate(errors.items(field(blank, "options"), f"{path}.options", 2, MAX_OPTIONS))
        ]
        if len(set(options)) != len(options):
            errors.add(f"{path}.options", "Options must be distinct.")
        if field(blank, "answer") not in options:
            errors.add(f"{path}.answer", "Pick the correct option.")
        normalized.append({"id": blank_id, "label": label, "options": options, "answer": field(blank, "answer")})
    template, mode, used = template_placeholders(errors, payload, ids)
    if template and used != set(ids):
        errors.add("payload.template", "Every dropdown must appear in the template exactly once.")
    return {"blanks": normalized, "template": template, "templateMode": mode}


def validate_drag_drop(payload, errors):
    items = [
        errors.text(item, f"payload.items.{index}", limit=MAX_OPTION_TEXT)
        for index, item in enumerate(errors.items(payload.get("items"), "payload.items", 2))
    ]
    if len(set(items)) != len(items):
        errors.add("payload.items", "Items must be distinct.")
    reuse = bool(payload.get("reuse"))
    ids, normalized = [], []
    for index, path, slot, slot_id, label in entries(errors, payload, "slots", ids):
        if field(slot, "answer") not in items:
            errors.add(f"{path}.answer", "Pick one of the items.")
        normalized.append({"id": slot_id, "label": label, "answer": field(slot, "answer"), "group": "", "index": index})
    answers = [slot["answer"] for slot in normalized]
    if not reuse and len({answer for answer in answers if isinstance(answer, str)}) != len(answers):
        errors.add("payload.slots", "Each item can be used only once unless reuse is allowed.")
    template, mode, _ = template_placeholders(errors, payload, ids)
    return {"items": items, "slots": normalized, "reuse": reuse, "template": template, "templateMode": mode}


def validate_statements(payload, errors):
    columns = payload.get("columns") or DEFAULT_COLUMNS
    columns = [
        errors.text(column, f"payload.columns.{index}", limit=MAX_OPTION_TEXT)
        for index, column in enumerate(errors.items(columns, "payload.columns", 2, MAX_OPTIONS))
    ]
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
    "multiple_choice": validate_multiple_choice,
    "dropdown": validate_dropdown,
    "drag_drop": validate_drag_drop,
    "statements": validate_statements,
    "answer_reveal": lambda payload, errors: {},
}


def panel_kind(errors, kind, path):
    if kind not in PANEL_KINDS:
        errors.add(path, "Choose case study or scenario.")
    return kind


def panel_title(errors, title, path):
    return errors.text(title, path, limit=MAX_PANEL_TITLE)


def panel_text(errors, text, path, required=True):
    return errors.text(text, path, required=required, limit=MAX_PANEL_TEXT)


def validate_panel(panels, data, errors):
    panel_id, new_panel = data.get("panel_id"), data.get("new_panel")
    if panel_id is not None and new_panel:
        errors.add("panel_id", "Pick an existing case study or scenario, or write a new one, not both.")
    if panel_id is not None:
        panel = (
            next((candidate for candidate in panels if candidate.id == panel_id), None)
            if isinstance(panel_id, str)
            else None
        )
        if panel is None:
            errors.add("panel_id", "Choose a case study or scenario of this exam.")
        return panel, None
    if not new_panel:
        return None, None
    html = field(new_panel, "html")
    has_html = isinstance(html, str) and bool(html.strip())
    return None, {
        "kind": panel_kind(errors, field(new_panel, "kind"), "new_panel.kind"),
        "title": panel_title(errors, field(new_panel, "title"), "new_panel.title"),
        "markdown": panel_text(
            errors,
            (field(new_panel, "markdown") or "") if has_html else field(new_panel, "markdown"),
            "new_panel.markdown",
            required=not has_html,
        ),
        "html": panel_text(errors, html, "new_panel.html", required=False) if has_html else "",
    }


def is_prose_template(payload):
    """A question that is one sentence with the answers inside it has no text apart from its template."""
    template = payload.get("template")
    return payload.get("templateMode") == "prose" and isinstance(template, str) and bool(template.strip())


def validate_submission(exam, panels, data):
    if not isinstance(data, dict):
        raise ValidationError({"non_field_errors": "Send a JSON object."})
    errors = Errors()
    question_type = data.get("type")
    if question_type not in QUESTION_TYPES:
        errors.add("type", f"Choose one of {QUESTION_TYPES}.")
    area_id = data.get("area_id")
    area = (
        next((candidate for candidate in exam.areas if candidate["id"] == area_id), None) if is_whole(area_id) else None
    )
    if area is None:
        errors.add("area_id", "Choose one of this exam's areas.")
    panel, new_panel = validate_panel(panels, data, errors)
    payload = data.get("payload") or {}
    if not isinstance(payload, dict):
        errors.add("payload", "Must be an object.")
        payload = {}
    cleaned = {
        "type": question_type,
        "area": area,
        "stem": errors.text(data.get("stem"), "stem", required=not is_prose_template(payload), limit=MAX_LONG_TEXT),
        "explanation": errors.text(data.get("explanation") or "", "explanation", required=False, limit=MAX_LONG_TEXT),
        "answer_text": errors.text(
            data.get("answer_text") or "", "answer_text", required=question_type == "answer_reveal", limit=MAX_LONG_TEXT
        ),
        "panel": panel,
        "new_panel": new_panel,
    }
    if question_type in VALIDATORS:
        cleaned["payload"] = {**EMPTY_PAYLOAD, **VALIDATORS[question_type](payload, errors)}
    if errors.messages:
        raise ValidationError(errors.messages)
    return cleaned

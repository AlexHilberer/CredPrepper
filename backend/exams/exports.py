import hashlib
import json
from datetime import datetime, timedelta, timezone

from rest_framework.exceptions import ValidationError

from .store import exports as export_store
from .store.records import PANEL_KINDS, QUESTION_TYPES, ExportRecord, now_iso

DEFAULT_OPTIONS = {
    "solutions": False, "explanations": True, "unverified": False, "area": [], "context": [], "type": [],
    "order": "area", "case_studies": "appendix", "scenarios": "inline",
}
STANDARD_VARIANTS = [
    {"id": "questions", "label": "Questions only", "options": {}},
    {"id": "solutions", "label": "With solutions", "options": {"solutions": True, "explanations": False}},
    {"id": "explained", "label": "With solutions and explanations", "options": {"solutions": True, "explanations": True}},
]
STALE_REQUEST = timedelta(hours=2)
CONTEXTS = [*PANEL_KINDS, "none"]


def choice(options, name, allowed, errors):
    value = options.get(name, DEFAULT_OPTIONS[name])
    if value not in allowed:
        errors[name] = f"Choose one of {allowed}."
    return value


def chosen_list(options, name, allowed, errors):
    values = options.get(name, [])
    if not isinstance(values, list) or any(value not in allowed for value in values):
        errors[name] = f"Use a list of {allowed}."
        return []
    return sorted(set(values))


def normalize(raw, area_ids=()):
    """Complete, validated export options; two requests that mean the same thing get the same options (and so the same key)."""
    raw = raw if isinstance(raw, dict) else {}
    errors = {}
    options = {name: raw.get(name, default) for name, default in DEFAULT_OPTIONS.items()}
    for name in ("solutions", "explanations", "unverified"):
        if not isinstance(options[name], bool):
            errors[name] = "Must be true or false."
    options["order"] = choice(raw, "order", ["area", "random"], errors)
    options["case_studies"] = choice(raw, "case_studies", ["appendix", "inline"], errors)
    options["scenarios"] = choice(raw, "scenarios", ["appendix", "inline"], errors)
    options["area"] = chosen_list(raw, "area", [*(str(area_id) for area_id in area_ids), "none"], errors)
    options["context"] = chosen_list(raw, "context", CONTEXTS, errors)
    options["type"] = chosen_list(raw, "type", QUESTION_TYPES, errors)
    if errors:
        raise ValidationError(errors)
    options["explanations"] = options["explanations"] and options["solutions"]
    return options


def key_of(options):
    return hashlib.sha1(json.dumps(options, sort_keys=True).encode()).hexdigest()[:16]


def state_of(exam, record):
    """missing | building | failed | ready | outdated (a file exists but the exam changed since)."""
    if record is None:
        return "missing"
    if record.status in ("queued", "building"):
        return "missing" if datetime.fromisoformat(record.requested_at) < datetime.now(timezone.utc) - STALE_REQUEST else "building"
    if record.status == "failed":
        return "failed"
    return "ready" if record.source_version == exam.version else "outdated"


def request_export(exam, options, force=False):
    """Queue a build unless a current one exists or is already under way. Returns the resulting state."""
    key = key_of(options)
    record = export_store.get_export(exam.slug, key)
    state = state_of(exam, record)
    if state in ("ready", "building") and not force:
        return key, state
    export_store.save_export(ExportRecord(exam=exam.slug, key=key, options=options, source_version=record.source_version if record else "", generated_at=record.generated_at if record else "", size=record.size if record else 0))
    export_store.enqueue({"exam": exam.slug, "provider": exam.provider, "key": key, "options": options, "requested_at": now_iso()})
    return key, "building"


def variant_status(exam, variant):
    options = normalize(variant["options"])
    key = key_of(options)
    record = export_store.get_export(exam.slug, key)
    state = state_of(exam, record)
    has_file = bool(record and record.generated_at)
    return {
        "id": variant["id"], "label": variant["label"], "key": key, "state": state, "options": options,
        "generated_at": record.generated_at if has_file else None, "size": record.size if has_file else 0,
        "url": f"/api/exports/{exam.provider}/{exam.slug}/{key}.pdf" if has_file else None,
    }

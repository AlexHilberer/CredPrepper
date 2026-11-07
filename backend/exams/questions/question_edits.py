import json
from pathlib import Path

from exams.ai import embeddings
from exams.questions.problems import accepted_ids, problems_of, question_row
from exams.questions.question_validation import VALIDATORS, Errors
from exams.store import catalog, lifecycle, questions
from exams.store.records import STATUS_UNVERIFIED, full_payload, now_iso

EDITS_FILE = Path(__file__).parent / "data" / "question_edits.json"
SETTABLE = ("type", "stem", "explanation", "answer_text", "payload")
EDITOR = "question-edits"


class EditError(Exception):
    pass


def load_edits(path=EDITS_FILE):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def localize(value, exam):
    """Image links in the edits are written relative to the exam (`images/x.png`), like the source data."""
    if isinstance(value, str):
        return value.replace("](images/", f"](/api/media/{exam.provider}/{exam.slug}/images/")
    if isinstance(value, list):
        return [localize(item, exam) for item in value]
    if isinstance(value, dict):
        return {key: localize(item, exam) for key, item in value.items()}
    return value


def check_payload(question_type, payload, label):
    errors = Errors()
    VALIDATORS[question_type](payload, errors)
    if errors.messages:
        raise EditError(f"{label}: invalid {question_type} payload: {errors.messages}")


def target_values(entry, question, exam, label):
    """The field values the entry wants, from `set` and `stem_replace`; the stem replacements are
    skipped once applied.
    """
    wanted = localize({key: value for key, value in entry.get("set", {}).items() if key in SETTABLE}, exam)
    unknown = set(entry.get("set", {})) - set(SETTABLE)
    if unknown:
        raise EditError(f"{label}: cannot set {sorted(unknown)}")
    stem = wanted.get("stem", question.stem)
    for old, new in entry.get("stem_replace", []):
        old, new = localize(old, exam), localize(new, exam)
        if stem.count(old) > 1:
            raise EditError(f"{label}: the text to replace appears more than once")
        stem = stem.replace(old, new)
    if stem != question.stem or "stem" in wanted:
        wanted["stem"] = stem.strip()
    if "payload" in wanted:
        wanted["payload"] = full_payload(wanted["payload"])
    if "payload" in wanted or "type" in wanted:
        check_payload(wanted.get("type", question.type), wanted.get("payload", question.payload), label)
    if "stem" in wanted and not wanted["stem"]:
        raise EditError(f"{label}: the stem would be empty")
    return {key: value for key, value in wanted.items() if getattr(question, key) != value}


def apply_entry(entry, exam, question):
    label = f"{exam.slug}.{question.number}"
    if entry.get("delete"):
        question.deleted_at, question.deleted_by = now_iso(), EDITOR
        return ["deleted"]
    changed = []
    content = target_values(entry, question, exam, label)
    if content:
        for key, value in content.items():
            setattr(question, key, value)
        question.status, question.verified_by, question.verified_at = STATUS_UNVERIFIED, "", ""
        question.updated_by, question.updated_at = EDITOR, now_iso()
        changed.append("content")
    if "area" in entry:
        match = next((item for item in exam.areas if item["name"] == entry["area"]), None)
        if match is None:
            raise EditError(f"{label}: the exam has no area named {entry['area']!r}")
        if question.area_id != match["id"]:
            question.area_id = match["id"]
            changed.append("area")
    present = {item["id"] for item in problems_of(question_row(question))}
    wanted = accepted_ids(question.accepted) | (set(entry.get("accept", [])) & present)
    if wanted != accepted_ids(question.accepted):
        question.accepted = ",".join(sorted(wanted))
        changed.append("accepted")
    return changed


def apply_edits(entries, write=lambda text: None):
    """Safe to repeat: a question that already has the wanted values is left alone."""
    counts = {"changed": 0, "unchanged": 0, "skipped": 0}
    touched = set()
    for entry in entries:
        exam = catalog.get_exam(entry["exam"])
        question = questions.get_question(entry["exam"], entry["number"]) if exam else None
        if question is not None and question.deleted_at and entry.get("delete"):
            counts["unchanged"] += 1
            continue
        if question is not None and (question.verified_by or question.retired) and not question.deleted_at:
            counts["skipped"] += 1
            write(
                f"skipped {entry['exam']}.{entry['number']}: "
                + (f"verified by {question.verified_by}" if question.verified_by else "retired")
            )
            continue
        if exam is None or question is None or question.deleted_at:
            counts["skipped"] += 1
            write(f"skipped {entry['exam']}.{entry['number']}: not found or deleted")
            continue
        changed = apply_entry(entry, exam, question)
        if changed:
            questions.save_question(question)
            if "content" in changed:
                embeddings.refresh_question(question)
            touched.add(exam.slug)
            counts["changed"] += 1
        else:
            counts["unchanged"] += 1
    for slug in touched:
        lifecycle.recount(slug)
    return counts

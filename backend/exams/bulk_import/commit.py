"""Adds the accepted candidates of an import to their exam as unverified questions."""
import re
import hashlib
from uuid import uuid4

from django.conf import settings
from rest_framework.exceptions import ValidationError

from .. import embeddings
from ..exceptions import TemporarilyUnavailable
from ..question_validation import validate_submission
from ..permissions import Permissions
from ..store import catalog, files, imports, lifecycle, panels as panel_store, questions
from ..store.records import Panel, Question, now_iso
from ..submissions import apply_content
from ..uploads import CONTENT_TYPES
from .processing import image_prefix

NUMBER_ATTEMPTS = 5


def send_back(item):
    item.errors["commit"] = "No longer valid; edit it and accept again."
    item.category, item.decision = "attention", "pending"


def staged_links(data, job_id):
    return set(re.findall(re.escape(image_prefix(job_id)) + r"([0-9a-f]{20}\.[a-z]+)", str(data)))


def replace_links(value, mapping):
    if isinstance(value, str):
        for old, new in mapping.items():
            value = value.replace(old, new)
        return value
    if isinstance(value, list):
        return [replace_links(item, mapping) for item in value]
    if isinstance(value, dict):
        return {key: replace_links(item, mapping) for key, item in value.items()}
    return value


def publish_images(job_id, accepted):
    """Copy the staged images the accepted questions use into the permanent uploads; {staged link: upload link}."""
    mapping = {}
    for item in accepted:
        for name in staged_links(item.data, job_id):
            old = f"{image_prefix(job_id)}{name}"
            if old not in mapping:
                content = files.get("imports", f"{job_id}/images/{name}")
                if content is not None:
                    extension = name.rsplit(".", 1)[1]
                    target = f"questions/{uuid4().hex}.{extension}"
                    files.put("uploads", target, content, CONTENT_TYPES[extension])
                    mapping[old] = f"{settings.UPLOAD_URL}{target}"
    return mapping


def reserve_and_create(exam_slug, build, first_number):
    """Create the question with the first free number at or after `first_number`; returns it."""
    number = first_number
    for _ in range(NUMBER_ATTEMPTS):
        question = build(number)
        try:
            questions.create_question(question)
            return question
        except questions.QuestionNumberTaken:
            number = questions.next_number(exam_slug)
    raise TemporarilyUnavailable(f"Could not reserve question numbers in {exam_slug}; try again.")


def already_created(exam_slug, item, cleaned, username):
    """The question an earlier, interrupted commit already made for this item (same author, type and stem near the number it had reserved), else None."""
    for number in range(item.number, item.number + NUMBER_ATTEMPTS):
        found = questions.get_question(exam_slug, number)
        if found and found.created_by == username and found.type == cleaned["type"] and found.stem == cleaned["stem"]:
            return found
    return None


def add_accepted(job, exam, user):
    """Create questions for every accepted candidate; returns [(index, number)]. Candidates that no longer validate are left pending."""
    rows = [row for row in imports.scan_items(job.id) if row["decision"] == "accepted"]
    accepted = [imports.fetch_items(job.id, [row["index"] for row in rows[start:start + imports.FETCH_SIZE]]) for start in range(0, len(rows), imports.FETCH_SIZE)]
    accepted = sorted((item for group in accepted for item in group.values()), key=lambda item: item.index)
    mapping = publish_images(job.id, accepted)
    existing_panels = panel_store.list_panel_summaries(exam.slug)
    made_panels, created = {}, []
    may_retire = Permissions(user).can_maintain(exam.slug)
    next_number = questions.next_number(exam.slug)
    for item in accepted:
        data = replace_links(item.data, mapping)
        try:
            cleaned = validate_submission(exam, existing_panels, data)
        except ValidationError:
            imports.update_item(job.id, item.index, send_back)
            continue
        panel = cleaned["panel"]
        if cleaned["new_panel"]:
            key = item.panel_key or f"item-{item.index}"
            if key not in made_panels:
                panel_id = hashlib.sha1(f"{job.id}/{key}".encode()).hexdigest()[:16]
                made_panels[key] = Panel(exam=exam.slug, id=panel_id, ref=f"import/{job.id}/{panel_id}", created_by=user.username, **cleaned["new_panel"])
                panel_store.save_panel(made_panels[key])
            panel = made_panels[key]

        def build(number, cleaned=cleaned, panel=panel, item=item):
            question = Question(exam=exam.slug, number=number, type=cleaned["type"], created_by=user.username)
            apply_content(question, cleaned, panel)
            if item.retired and may_retire:
                question.retired, question.retired_by, question.retired_at, question.retired_reason = True, user.username, now_iso(), "Marked retired in the import file."
            return question

        question = already_created(exam.slug, item, cleaned, user.username) if item.number else None
        if question is None:
            imports.update_item(job.id, item.index, lambda stored, number=next_number: setattr(stored, "number", number))
            question = reserve_and_create(exam.slug, build, next_number)
        next_number = max(next_number, question.number + 1)
        imports.update_item(job.id, item.index, lambda stored, number=question.number: (setattr(stored, "decision", "added"), setattr(stored, "number", number)))
        created.append((item.index, question.number))
    return created


def commit(job_id, user):
    """Add the accepted candidates, recount once, refresh vectors once and update the job and items; returns the added numbers."""
    job = imports.get_job(job_id)
    exam = catalog.get_exam(job.exam)
    created = add_accepted(job, exam, user)
    if created:
        lifecycle.recount(exam.slug)
        embeddings.refresh_exam(exam.slug)
    counts = imports.summary(job_id)
    imports.update_job(job_id, lambda stored: (setattr(stored, "counts", counts), setattr(stored, "status", "review" if counts["pending"] else "done")))
    return [number for _, number in created]

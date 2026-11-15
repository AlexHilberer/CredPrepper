"""Adds the accepted candidates of an import to their exam as unverified questions."""

import hashlib
import json
import logging
import re
from uuid import uuid4

from django.conf import settings
from rest_framework.exceptions import ValidationError

from exams.accounts.permissions import Permissions
from exams.ai import embeddings
from exams.core import boilerplate
from exams.core.exceptions import TemporarilyUnavailable
from exams.core.images import CONTENT_TYPES
from exams.imports.jobs import processing
from exams.imports.jobs.areas import merged_areas
from exams.imports.jobs.processing import claim, image_prefix
from exams.imports.matching import panel_match
from exams.questions import source_pages
from exams.questions.question_validation import validate_submission
from exams.questions.submissions import apply_content
from exams.store import catalog, files, imports, lifecycle, questions, users
from exams.store import panels as panel_store
from exams.store.images import store_crop_source
from exams.store.import_files import wide_blob
from exams.store.records import STATUS_VERIFIED, Panel, Question, now_iso

NUMBER_ATTEMPTS = 5
logger = logging.getLogger(__name__)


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
                    publish_wide(job_id, name, target)
    return mapping


def publish_wide(job_id, name, target):
    """Keep the roomier picture a figure was cut from beside its upload, so the crop can be widened later."""
    record = files.get("imports", wide_blob(job_id, name))
    wide = json.loads(record) if record else None
    content = files.get("imports", f"{job_id}/images/{wide['image']}") if wide else None
    if content is not None:
        wide_target = f"questions/{uuid4().hex}.jpg"
        files.put("uploads", wide_target, content, CONTENT_TYPES["jpg"])
        store_crop_source(target, f"{settings.UPLOAD_URL}{wide_target}", wide["box"])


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
    """The question an earlier, interrupted commit already made for this item (same author, type and
    stem near the number it had reserved), else None.
    """
    for number in range(item.number, item.number + NUMBER_ATTEMPTS):
        found = questions.get_question(exam_slug, number)
        if (
            found
            and username in (found.created_by, found.loaded_by)
            and found.type == cleaned["type"]
            and found.stem == cleaned["stem"]
        ):
            return found
    return None


def replace_numbers(accepted):
    """{index: number} that keeps the numbers of the file when every candidate has a different one, else {}."""
    numbers = [item.source_number for item in accepted]
    return (
        {item.index: item.source_number for item in accepted}
        if all(numbers) and len(set(numbers)) == len(numbers)
        else {}
    )


def clear_exam(exam_slug):
    """Delete every question and panel of an exam so a `replace` load starts empty."""
    questions.delete_questions(exam_slug)
    for panel in panel_store.list_panels(exam_slug):
        panel_store.delete_panel(exam_slug, panel.id)


def add_accepted(job, exam, user, on_progress=lambda done, total: None):
    """Create questions for every accepted candidate, returning [(index, number)]."""
    rows = [row for row in imports.scan_items(job.id) if row["decision"] == "accepted"]
    accepted = [
        imports.fetch_items(job.id, [row["index"] for row in rows[start : start + imports.FETCH_SIZE]])
        for start in range(0, len(rows), imports.FETCH_SIZE)
    ]
    accepted = sorted((item for group in accepted for item in group.values()), key=lambda item: item.index)
    mapping = publish_images(job.id, accepted)
    existing_panels = panel_store.list_panel_summaries(exam.slug)
    made_panels, created = {}, []
    known = panel_match.known_panels(exam.slug)
    may_retire = Permissions(user).can_maintain(exam.slug)
    next_number = questions.next_number(exam.slug)
    planned = replace_numbers(accepted) if job.mode == "replace" else {}
    for position, item in enumerate(accepted):
        on_progress(position, len(accepted))
        data = replace_links(item.data, mapping)
        same = (
            panel_match.find(known, processing.panel_text(data.get("new_panel")))
            if data.get("new_panel") and not data.get("panel_id")
            else None
        )
        if same:
            data = {
                **data,
                "new_panel": None,
                "panel_id": same.id,
            }  # reword of a case study or scenario the exam already has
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
                made_panels[key] = Panel(
                    exam=exam.slug,
                    id=panel_id,
                    ref=f"import/{job.id}/{panel_id}",
                    created_by=user.username,
                    **cleaned["new_panel"],
                )
                panel_store.save_panel(made_panels[key])
                existing_panels.append(made_panels[key])
                known.append(
                    (
                        made_panels[key],
                        boilerplate.words(boilerplate.plain(made_panels[key].markdown or made_panels[key].html)),
                    )
                )
            panel = made_panels[key]

        def build(number, cleaned=cleaned, panel=panel, item=item):
            question = Question(exam=exam.slug, number=number, type=cleaned["type"])
            apply_content(question, cleaned, panel)
            if job.auto_approve:
                question.status, question.loaded_by = STATUS_VERIFIED, user.username
            else:
                question.created_by = user.username
            if item.pages:
                question.source_pages, question.source_file = (
                    source_pages.links_for(exam.slug, number, item.pages),
                    job.filename,
                )
            if item.retired and may_retire:
                question.retired, question.retired_by, question.retired_at, question.retired_reason = (
                    True,
                    user.username,
                    now_iso(),
                    "Marked retired in the import file.",
                )
            return question

        question = already_created(exam.slug, item, cleaned, user.username) if item.number else None
        if question is None:
            target = planned.get(item.index, next_number)
            imports.update_item(job.id, item.index, lambda stored, number=target: setattr(stored, "number", number))
            question = reserve_and_create(exam.slug, build, target)
        source_pages.copy_pages(job.id, question)
        next_number = max(next_number, question.number + 1)
        imports.update_item(
            job.id,
            item.index,
            lambda stored, number=question.number: (
                setattr(stored, "decision", "added"),
                setattr(stored, "number", number),
            ),
        )
        created.append((item.index, question.number))
    return created


def run_commit(job_id):
    """Worker entry: add the questions the committing person accepted; a failure puts the job back into
    review with the reason.
    """
    job = claim(job_id, "committing", "Adding the questions")
    if job is None:
        return
    user = users.find_user(job.committer)
    try:
        if user is None:
            raise ValueError("The person who started adding these questions no longer exists.")
        commit(job.id, user)
    except Exception:
        logger.exception("Adding the questions of import %s failed", job_id)
        message = "Adding the questions failed; try again."
        imports.update_job(
            job_id,
            lambda stored: (
                setattr(stored, "status", "review"),
                setattr(stored, "error", message),
                setattr(stored, "done", 0),
                setattr(stored, "total", 0),
            ),
        )


def commit(job_id, user):
    """Add the accepted candidates, recount once, refresh vectors once and update the job and items;
    returns the added numbers.
    """
    job = imports.get_job(job_id)
    exam = catalog.get_exam(job.exam)
    rows = imports.scan_items(job_id)
    if job.mode == "replace" and not job.cleared and any(row["decision"] == "accepted" for row in rows):
        clear_exam(exam.slug)
        imports.update_job(job_id, lambda stored: setattr(stored, "cleared", True))
    if job.mode == "replace" and job.replace_areas:
        exam.areas = merged_areas(exam.areas, job.replace_areas)  # the file's areas, now that the old questions are gone
        catalog.save_exam(exam)
    created = add_accepted(
        job,
        exam,
        user,
        lambda done, total: (
            done % 10 == 0 and imports.set_progress(job_id, f"Adding questions {done} of {total}", done, total)
        ),
    )
    imports.set_progress(job_id, "Updating the duplicate search")
    if created:
        lifecycle.recount(exam.slug)
        embeddings.refresh_exam(exam.slug)
    counts = imports.summary(job_id)
    imports.update_job(
        job_id,
        lambda stored: (
            setattr(stored, "counts", counts),
            setattr(stored, "error", ""),
            setattr(stored, "done", 0),
            setattr(stored, "total", 0),
            setattr(stored, "status", "review" if counts["pending"] else "done"),
            setattr(stored, "auto_approve", stored.auto_approve and not counts["pending"]),  # the rest is a manual review
        ),
    )
    return [number for _, number in created]

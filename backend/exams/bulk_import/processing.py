"""Turns an uploaded JSON or ZIP into reviewable candidates: validate, stage images, find the closest questions."""
import logging

from django.conf import settings
from rest_framework.exceptions import ValidationError

from ..foundry import EmbeddingUnavailable
from ..store import catalog, files, imports
from ..uploads import CONTENT_TYPES
from . import archive, duplicates, images, json_format

logger = logging.getLogger(__name__)


def source_name(job_id):
    return f"{job_id}/source"


def image_prefix(job_id):
    return f"/api/imports/{job_id}/images/"


def fail(job_id, message):
    imports.update_job(job_id, lambda job: (setattr(job, "status", "failed"), setattr(job, "error", message)))


def message_of(error):
    detail = error.detail
    return "; ".join(f"{key}: {value}" for key, value in detail.items()) if isinstance(detail, dict) else str(detail)


def category_of(errors, top_score):
    if errors:
        return "attention"
    return "duplicate" if top_score >= settings.SIMILARITY_THRESHOLD else "clean"


def exam_areas(job, meta, area_names, raw):
    """The areas to validate against: the exam's own, or the file's list (else the names its questions use) for a proposed exam."""
    if job.exam:
        exam = catalog.get_exam(job.exam)
        return exam.areas if exam else None
    names = area_names or sorted({name for question in raw if isinstance(question, dict) for name in [question.get("area") or question.get("topic")] if isinstance(name, str) and name.strip()})
    return [{"id": position, "name": name} for position, name in enumerate(names, 1)]


def process_document(job_id):
    """Read the job's source, stage candidates and images and leave the job in review (or failed with the reason)."""
    job = imports.get_job(job_id)
    data = files.get("imports", source_name(job_id))
    if data is None:
        return fail(job_id, "The uploaded file is missing.")
    imports.update_job(job_id, lambda stored: (setattr(stored, "status", "processing"), setattr(stored, "stage", "Reading the file")))
    try:
        document, found_files = archive.read_upload(data)
        meta, panels, area_names, raw = json_format.read_document(document)
    except ValidationError as error:
        return fail(job_id, message_of(error))
    areas = exam_areas(job, meta, area_names, raw)
    if areas is None:
        return fail(job_id, f"The exam {job.exam} no longer exists.")
    raw, panels, staged, image_problems = images.rewrite_all(raw, panels, found_files, image_prefix(job_id))
    for name, content in staged.items():
        files.put("imports", f"{job_id}/images/{name}", content, CONTENT_TYPES[name.rsplit(".", 1)[1]])
    candidates = json_format.translate(raw, areas, panels)
    for index, message in image_problems.items():
        candidates[index].errors["images"] = message
        candidates[index].cleaned = None
    matches = find_matches(job, candidates)
    items = [item_of(job_id, candidate, matches[position] if matches else []) for position, candidate in enumerate(candidates)]
    imports.save_items(items)
    counts = imports.summary(job_id)

    def finish(stored):
        stored.status, stored.counts, stored.stage = "review", counts, "" if matches is not None else "Duplicate check was not available."
        if not stored.exam:
            stored.new_exam = {**meta, **stored.new_exam, "areas": [area["name"] for area in areas]}

    imports.update_job(job_id, finish)


def find_matches(job, candidates):
    """Closest questions per candidate for an existing exam; None when there is no exam to compare with or detection is unavailable."""
    if not job.exam:
        return None
    try:
        return duplicates.closest(job.exam, [candidate.data for candidate in candidates])
    except EmbeddingUnavailable as error:
        logger.warning("Duplicate check of import %s failed: %r", job.id, error)
        return None


def item_of(job_id, candidate, matches):
    data = {**candidate.data, "area_id": candidate.data.get("area_id") or 0}
    top = max((match["score"] for match in matches), default=0.0)
    return imports.ImportItem(
        job=job_id, index=candidate.index, data=data, area_name=candidate.area_name, panel_key=candidate.panel_key or "", source_url=candidate.source_url,
        retired=candidate.retired, errors=candidate.errors, matches=matches, category=category_of(candidate.errors, top),
    )

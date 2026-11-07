import hashlib
import json
import mimetypes
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from django.conf import settings

from exams.ai import embeddings
from exams.store import catalog, files, lifecycle, questions
from exams.store import panels as panel_store
from exams.store.records import STATUS_VERIFIED, Exam, Panel, Provider, Question

PAYLOAD_FIELDS = [
    "choices",
    "answers",
    "blanks",
    "statements",
    "columns",
    "slots",
    "items",
    "template",
    "templateMode",
    "reuse",
]
FLAG_FIELDS = ["source_explanation_fallback", "source_choice_repair", "source_explanation_missing"]
IMAGE_LINK = re.compile(r'(\]\(|src=")(?:\.\./)?images/')
RETIRED_SUFFIX = " Retired"
UPLOAD_THREADS = 16


def rewrite_images(value, base_url):
    if isinstance(value, str):
        return IMAGE_LINK.sub(lambda match: f"{match.group(1)}{base_url}images/", value)
    if isinstance(value, list):
        return [rewrite_images(item, base_url) for item in value]
    if isinstance(value, dict):
        return {key: rewrite_images(item, base_url) for key, item in value.items()}
    return value


def find_exam_files(data_dir):
    for exam_file in sorted(Path(data_dir).glob("*/*/*.json")):
        if exam_file.stem == exam_file.parent.name:
            yield exam_file


class ImportConflict(Exception):
    pass


def upload_images(exam_dir):
    """Copy the exam's images to blob storage; images that are already there with the same size are skipped."""
    prefix = f"{exam_dir.parent.name}/{exam_dir.name}/images/"
    images = [path for path in sorted((exam_dir / "images").glob("*")) if path.is_file()]

    def upload(path):
        name = prefix + path.name
        if files.size_of("media", name) != path.stat().st_size:
            files.put(
                "media", name, path.read_bytes(), mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            )

    with ThreadPoolExecutor(UPLOAD_THREADS) as pool:
        list(pool.map(upload, images))
    return len(images)


def load_panel(exam, exam_dir, ref, kind, base_url, cache):
    """Update panels in place so user questions linked to them keep their link."""
    if ref not in cache:
        data = json.loads((exam_dir / ref).read_text(encoding="utf-8"))
        existing = {panel.id: panel for panel in panel_store.list_panels(exam.slug)}
        panel_id = hashlib.sha1(ref.encode()).hexdigest()[:16]
        panel = existing.get(panel_id) or Panel(exam=exam.slug, id=panel_id, kind=kind, ref=ref, title="")
        panel.kind, panel.title, panel.html = kind, data["title"], rewrite_images(data["html"], base_url)
        panel_store.save_panel(panel)
        cache[ref] = panel
    return cache[ref]


def area_id_for(exam, name):
    for area in exam.areas:
        if area["name"] == name:
            return area["id"]
    area = {"id": exam.take_area_id(), "name": name, "position": len(exam.areas)}
    exam.areas.append(area)
    return area["id"]


def hash_source(exam_dir):
    digest = hashlib.sha256()
    for path in sorted(exam_dir.rglob("*.json")):
        digest.update(path.relative_to(exam_dir).as_posix().encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()


def import_exam(exam_file, with_images=True):
    exam_dir = exam_file.parent
    data = json.loads(exam_file.read_text(encoding="utf-8"))
    provider = catalog.get_provider(exam_dir.parent.name, include_deleted=True) or Provider(
        slug=exam_dir.parent.name, name=data["provider"]
    )
    provider.name = data["provider"]
    catalog.save_provider(provider)
    title = data["exam_title"]
    exam = catalog.get_exam(exam_dir.name, include_deleted=True) or Exam(
        provider=provider.slug, slug=exam_dir.name, code="", title=""
    )
    if exam.deleted_at or provider.deleted_at:
        return exam, 0  # deleted exams stay deleted until an admin restores them
    exam.provider, exam.code, exam.title = provider.slug, data["exam_code"], title.removesuffix(RETIRED_SUFFIX)
    # Only set, never clear, so exams retired by hand on the Admin page stay retired.
    if title.endswith(RETIRED_SUFFIX):
        exam.is_retired = True
    rows = questions.scan(exam.slug, include_deleted=True)  # also the retired ones
    imported = [row for row in rows if not row["created_by"]]
    taken_numbers = {row["number"] for row in rows if row["created_by"]}
    collisions = sorted(taken_numbers & {raw["number"] for raw in data["questions"]})
    if collisions:
        raise ImportConflict(f"{exam.slug}: question numbers {collisions} are already used by user submissions")
    # Only a run that also copied the images records the fingerprint, so a skipped image upload is never forgotten.
    fingerprint = hash_source(exam_dir) if with_images else ""
    if rows and fingerprint and fingerprint == exam.source_hash:
        catalog.save_exam(exam)
        lifecycle.recount(exam.slug, content_changed=False)
        return exam, len(data["questions"])
    # Keep statuses edited since the last import; the source data only knows "Verified".
    previous_statuses = {row["number"]: row["status"] for row in imported}
    # Areas and accepted problems set by hand survive too (the source has no topic for some questions).
    previous_areas = {row["number"]: row["area_id"] for row in imported}
    previous_accepted = {row["number"]: row.get("accepted") or "" for row in imported}
    previous_deleted = {row["number"]: (row.get("deleted_at") or "", row.get("deleted_by") or "") for row in imported}
    # Questions a person verified or retired are never touched again, and the rest is upserted so readers never see a gap.
    protected = {row["number"] for row in imported if row["verified_by"] or row["retired"]}
    source_numbers = {raw["number"] for raw in data["questions"]}
    questions.delete_questions(
        exam.slug,
        [row["number"] for row in imported if row["number"] not in source_numbers and row["number"] not in protected],
    )

    base_url = f"{settings.MEDIA_URL}{exam_dir.parent.name}/{exam_dir.name}/"
    panels, records = {}, []
    for raw in data["questions"]:
        if raw["number"] in protected:
            continue
        raw = rewrite_images(raw, base_url)
        panel = None
        if raw["case_study_ref"]:
            panel = load_panel(exam, exam_dir, raw["case_study_ref"], "case_study", base_url, panels)
        elif raw["scenario_ref"]:
            panel = load_panel(exam, exam_dir, raw["scenario_ref"], "scenario", base_url, panels)
        records.append(
            Question(
                exam=exam.slug,
                number=raw["number"],
                type=raw["type"],
                status=previous_statuses.get(raw["number"], raw["status"] or STATUS_VERIFIED),
                area_id=area_id_for(exam, raw["topic"]) if raw["topic"] else previous_areas.get(raw["number"], 0),
                accepted=previous_accepted.get(raw["number"], ""),
                deleted_at=previous_deleted.get(raw["number"], ("", ""))[0],
                deleted_by=previous_deleted.get(raw["number"], ("", ""))[1],
                stem=raw["stemRaw"] or "",
                explanation=raw["explanation"] or "",
                answer_text=raw["answerText"] or "",
                payload={field: raw[field] for field in PAYLOAD_FIELDS},
                flags={field: raw[field] for field in FLAG_FIELDS if field in raw},
                panel_id=panel.id if panel else "",
                panel_kind=panel.kind if panel else "",
            )
        )
    questions.save_questions(records)
    if with_images:
        upload_images(exam_dir)
    exam.source_hash = fingerprint
    catalog.save_exam(exam)
    lifecycle.recount(exam.slug)
    embeddings.refresh_exam(exam.slug)
    return exam, len(records)

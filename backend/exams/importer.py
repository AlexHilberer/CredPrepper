import json
import re
from pathlib import Path

from django.conf import settings
from django.db import transaction

from .models import Area, ContextPanel, Exam, Provider, Question

PAYLOAD_FIELDS = ["choices", "answers", "blanks", "statements", "columns", "slots", "items", "template", "templateMode", "reuse"]
FLAG_FIELDS = ["source_explanation_fallback", "source_choice_repair", "source_explanation_missing"]
IMAGE_LINK = re.compile(r'(\]\(|src=")(?:\.\./)?images/')
RETIRED_SUFFIX = " Retired"


def rewrite_images(value, base_url):
    """Point relative image links in Markdown/HTML at the media URL of their exam folder."""
    if isinstance(value, str):
        return IMAGE_LINK.sub(lambda match: f"{match.group(1)}{base_url}images/", value)
    if isinstance(value, list):
        return [rewrite_images(item, base_url) for item in value]
    if isinstance(value, dict):
        return {key: rewrite_images(item, base_url) for key, item in value.items()}
    return value


def find_exam_files(data_dir):
    """Yield every <provider>/<exam>/<exam>.json, skipping scenario and case study files."""
    for exam_file in sorted(Path(data_dir).glob("*/*/*.json")):
        if exam_file.stem == exam_file.parent.name:
            yield exam_file


class ImportConflict(Exception):
    pass


def load_panel(exam, exam_dir, ref, kind, base_url, cache):
    """Update panels in place so user questions linked to them keep their link."""
    if ref not in cache:
        data = json.loads((exam_dir / ref).read_text(encoding="utf-8"))
        cache[ref], _ = ContextPanel.objects.update_or_create(
            exam=exam, ref=ref, defaults={"kind": kind, "title": data["title"], "html": rewrite_images(data["html"], base_url)}
        )
    return cache[ref]


def load_areas(exam, raw_questions):
    areas = {area.name: area for area in exam.areas.all()}
    for raw in raw_questions:
        if raw["topic"] and raw["topic"] not in areas:
            areas[raw["topic"]] = Area.objects.create(exam=exam, name=raw["topic"], position=len(areas))
    return areas


@transaction.atomic
def import_exam(exam_file):
    exam_dir = exam_file.parent
    data = json.loads(exam_file.read_text(encoding="utf-8"))
    provider, _ = Provider.objects.update_or_create(
        slug=exam_dir.parent.name, defaults={"name": data["provider"]}
    )
    title = data["exam_title"]
    defaults = {
        "provider": provider,
        "code": data["exam_code"],
        "title": title.removesuffix(RETIRED_SUFFIX),
    }
    # Only set, never clear, so exams retired by hand in the admin stay retired.
    if title.endswith(RETIRED_SUFFIX):
        defaults["is_retired"] = True
    exam, _ = Exam.objects.update_or_create(slug=exam_dir.name, defaults=defaults)
    imported = exam.questions.filter(created_by=None)
    taken_numbers = set(exam.questions.exclude(created_by=None).values_list("number", flat=True))
    collisions = sorted(taken_numbers & {raw["number"] for raw in data["questions"]})
    if collisions:
        raise ImportConflict(f"{exam.slug}: question numbers {collisions} are already used by user submissions")
    # Keep statuses edited in the admin; the source data only knows "Verified".
    previous_statuses = dict(imported.values_list("number", "status"))
    imported.delete()
    areas = load_areas(exam, data["questions"])

    base_url = f"{settings.MEDIA_URL}{exam_dir.parent.name}/{exam_dir.name}/"
    panels = {}
    questions = []
    for raw in data["questions"]:
        raw = rewrite_images(raw, base_url)
        panel = None
        if raw["case_study_ref"]:
            panel = load_panel(exam, exam_dir, raw["case_study_ref"], ContextPanel.Kind.CASE_STUDY, base_url, panels)
        elif raw["scenario_ref"]:
            panel = load_panel(exam, exam_dir, raw["scenario_ref"], ContextPanel.Kind.SCENARIO, base_url, panels)
        questions.append(
            Question(
                exam=exam,
                number=raw["number"],
                type=raw["type"],
                status=previous_statuses.get(raw["number"], raw["status"] or Question.Status.VERIFIED),
                area=areas.get(raw["topic"]) if raw["topic"] else None,
                stem=raw["stemRaw"] or "",
                explanation=raw["explanation"] or "",
                answer_text=raw["answerText"] or "",
                payload={field: raw[field] for field in PAYLOAD_FIELDS},
                flags={field: raw[field] for field in FLAG_FIELDS if field in raw},
                panel=panel,
            )
        )
    Question.objects.bulk_create(questions)
    return exam, len(questions)

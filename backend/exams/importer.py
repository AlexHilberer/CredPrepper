import json
import re
from pathlib import Path

from django.conf import settings
from django.db import transaction

from .models import ContextPanel, Exam, Provider, Question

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


def load_panel(exam, exam_dir, ref, kind, base_url, cache):
    if ref not in cache:
        data = json.loads((exam_dir / ref).read_text(encoding="utf-8"))
        cache[ref] = ContextPanel.objects.create(
            exam=exam, kind=kind, ref=ref, title=data["title"], html=rewrite_images(data["html"], base_url)
        )
    return cache[ref]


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
        "question_count": len(data["questions"]),
    }
    # Only set, never clear, so exams retired by hand in the admin stay retired.
    if title.endswith(RETIRED_SUFFIX):
        defaults["is_retired"] = True
    exam, _ = Exam.objects.update_or_create(slug=exam_dir.name, defaults=defaults)
    # Keep statuses edited in the admin; the source data only knows "Verified".
    previous_statuses = dict(exam.questions.values_list("number", "status"))
    exam.questions.all().delete()
    exam.panels.all().delete()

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
                topic=raw["topic"] or "",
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

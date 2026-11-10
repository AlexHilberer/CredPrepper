"""What an import says about its exam: an existing one, or a new one with a listed or proposed
provider, its areas and, at commit, the exam and provider an admin creates.
"""

from django.utils.text import slugify
from rest_framework.exceptions import ValidationError

from config.system_config import setting
from exams.catalog.admin_serializers import ExamCreateSerializer, ProviderCreateSerializer, code_taken_message
from exams.store import catalog

MAX_GIVEN_AREAS = setting("imports", "max_given_areas")


def text_of(value, limit):
    return value.strip()[:limit] if isinstance(value, str) else ""


def new_provider(new):
    """{provider: slug} for an existing provider, or {provider_name: name} for a proposed one that an
    admin creates when the exam is added.
    """
    slug, name = text_of(new.get("provider"), 100), text_of(new.get("provider_name"), 100)
    if slug:
        if catalog.get_provider(slug) is None:
            raise ValidationError({"new_exam.provider": "Choose a provider."})
        return {"provider": slug}
    if not slugify(name):
        raise ValidationError({"new_exam.provider": "Choose a provider, or name a new one."})
    if catalog.get_provider(slugify(name)):
        return {"provider": slugify(name)}
    if catalog.get_provider(slugify(name), include_deleted=True):
        raise ValidationError({"new_exam.provider": "A provider with this name was deleted; an admin can restore it."})
    return {"provider_name": name}


def given_areas(value):
    """The area names an uploader listed for a new exam (blank lines dropped); raises when there are
    too many, too long or repeated ones.
    """
    if value in (None, []):
        return []
    names = [text_of(name, 255) for name in value] if isinstance(value, list) else None
    if (
        names is None
        or len(names) > MAX_GIVEN_AREAS
        or len({name.lower() for name in names if name}) != len([name for name in names if name])
    ):
        raise ValidationError({"new_exam.areas": f"List up to {MAX_GIVEN_AREAS} different area names."})
    return [name for name in names if name]


def require_areas(job, new_exam):
    """A PDF has no areas of its own, so a new exam for one needs the uploader's list; a JSON file brings its own."""
    if new_exam and job.kind == "pdf" and not new_exam.get("areas_given"):
        raise ValidationError(
            {"new_exam.areas": "List the areas of the new exam, one per line; the questions are sorted into them."}
        )


def exam_details(data):
    """(exam slug, new exam dict) from a start request; exactly one of them."""
    if data.get("exam"):
        exam = catalog.get_exam(data["exam"]) if isinstance(data["exam"], str) else None
        if exam is None:
            raise ValidationError({"exam": "Choose an existing exam."})
        return exam.slug, {}
    new = data.get("new_exam")
    if not isinstance(new, dict) or not text_of(new.get("code"), 120) or not text_of(new.get("title"), 255):
        raise ValidationError({"exam": "Choose an exam, or give the provider, code and title of a new one."})
    taken = catalog.get_exam(slugify(new["code"]), include_deleted=True)
    if taken:
        raise ValidationError(
            {"new_exam.code": code_taken_message(taken) + ("" if taken.deleted_at else " Choose it instead.")}
        )
    details = {**new_provider(new), "code": text_of(new["code"], 120), "title": text_of(new["title"], 255)}
    areas = given_areas(new.get("areas"))
    if areas:
        details["areas_given"] = areas
    if text_of(new.get("official_url"), 500):
        details["official_url"] = text_of(new["official_url"], 500)
    return "", details


def ensure_provider(new):
    """The slug of the exam's provider; a proposed provider is created now (an admin is committing)."""
    if new.get("provider"):
        return new["provider"]
    if catalog.get_provider(slugify(new["provider_name"])):
        return slugify(new["provider_name"])  # made by an earlier attempt of this commit
    serializer = ProviderCreateSerializer(data={"name": new["provider_name"]})
    serializer.is_valid(raise_exception=True)
    return serializer.save().slug


def create_exam(job):
    new = job.new_exam
    serializer = ExamCreateSerializer(
        data={
            "provider": ensure_provider(new),
            "code": new.get("code"),
            "title": new.get("title"),
            "official_url": new.get("official_url", ""),
            "description": new.get("description", ""),
            "areas": new.get("areas") or [],
        }
    )
    serializer.is_valid(raise_exception=True)
    exam = serializer.save()
    provider = catalog.get_provider(exam.provider)
    if new.get("level") in (provider.levels if provider else []):
        exam.level = new["level"]
    exam.is_retired = new.get("retired") is True
    catalog.save_exam(exam)
    return exam

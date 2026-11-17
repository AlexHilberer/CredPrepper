from django.utils.text import slugify
from rest_framework import serializers

from exams.core.images import validated_image_extension
from exams.core.tally import has_duplicates
from exams.store import catalog
from exams.store.images import store_image
from exams.store.records import Exam, Provider

MAX_DESCRIPTION = 10_000


class ProviderCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    website_url = serializers.URLField(max_length=500, required=False, allow_blank=True)
    logo = serializers.FileField(required=False)

    def validate_name(self, name):
        if not slugify(name) or catalog.get_provider(slugify(name), include_deleted=True):
            raise serializers.ValidationError("A provider with this name already exists.")
        return name

    def validate_logo(self, logo):
        try:
            self.logo_extension = validated_image_extension(logo)
        except ValueError as refusal:
            raise serializers.ValidationError(str(refusal)) from refusal
        return logo

    def create(self, data):
        logo = data.get("logo")
        provider = Provider(slug=slugify(data["name"]), name=data["name"], website_url=data.get("website_url", ""))
        if logo:
            provider.logo = store_image(logo, "providers", self.logo_extension)
        catalog.save_provider(provider)
        return provider


def code_taken_message(existing):
    """Why a code cannot be used: another exam has it, or a deleted one still holds it until an admin
    restores it or removes it for good.
    """
    if existing.deleted_at:
        return "An exam with this code was deleted but still holds the code. An admin can restore it or remove it for good under Admin → Deleted."
    return "An exam with this code already exists."


class ExamCreateSerializer(serializers.Serializer):
    provider = serializers.CharField(
        error_messages={"blank": "Choose a provider.", "required": "Choose a provider.", "null": "Choose a provider."}
    )
    code = serializers.CharField(max_length=120)
    title = serializers.CharField(max_length=255)
    description = serializers.CharField(max_length=MAX_DESCRIPTION, required=False, allow_blank=True)
    official_url = serializers.URLField(max_length=500, required=False, allow_blank=True)
    areas = serializers.ListField(child=serializers.CharField(max_length=255), allow_empty=False)

    def validate_provider(self, slug):
        if catalog.get_provider(slug) is None:
            raise serializers.ValidationError("Choose a provider.")
        return slug

    def validate_code(self, code):
        if not slugify(code):
            raise serializers.ValidationError("Give the exam a code.")
        existing = catalog.get_exam(slugify(code), include_deleted=True)
        if existing:
            raise serializers.ValidationError(code_taken_message(existing))
        return code

    def validate_areas(self, areas):
        names = [name.strip() for name in areas]
        if has_duplicates(names):
            raise serializers.ValidationError("Area names must be distinct.")
        return names

    def create(self, data):
        areas = [
            {"id": position + 1, "name": name, "position": position} for position, name in enumerate(data["areas"])
        ]
        exam = Exam(
            provider=data["provider"],
            slug=slugify(data["code"]),
            code=data["code"],
            title=data["title"],
            description=data.get("description", ""),
            official_url=data.get("official_url", ""),
            areas=areas,
        )
        catalog.save_exam(exam)
        return exam


class ExamUpdateSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=120, required=False)
    title = serializers.CharField(max_length=255, required=False)
    description = serializers.CharField(max_length=MAX_DESCRIPTION, required=False, allow_blank=True)
    official_url = serializers.URLField(max_length=500, required=False, allow_blank=True)
    is_retired = serializers.BooleanField(required=False)
    level = serializers.CharField(max_length=40, required=False, allow_blank=True)

    def validate_code(self, code):
        """The code is only a label (the exam keeps its address), but no other exam may carry the same one."""
        code = code.strip()
        if not slugify(code):
            raise serializers.ValidationError("Give the exam a code.")
        for other in catalog.list_exams(include_deleted=True):
            if other.slug != self.context["exam"].slug and slugify(other.code) == slugify(code):
                raise serializers.ValidationError(code_taken_message(other))
        return code

    def validate_level(self, level):
        provider = catalog.get_provider(self.context["exam"].provider, include_deleted=True)
        if level and level not in (provider.levels if provider else []):
            raise serializers.ValidationError(
                f"Choose one of the provider's levels: {', '.join(provider.levels) if provider and provider.levels else 'none are set yet'}."
            )
        return level


class ProviderLevelsSerializer(serializers.Serializer):
    """The provider's ordered levels; `was` names the old level of a renamed entry so its exams follow."""

    levels = serializers.ListField(child=serializers.DictField(), max_length=8)

    def validate_levels(self, entries):
        names = []
        for entry in entries:
            name = str(entry.get("name", "")).strip()
            if not name or len(name) > 40:
                raise serializers.ValidationError("Every level needs a name of at most 40 characters.")
            names.append(name)
        if has_duplicates(names):
            raise serializers.ValidationError("Level names must be distinct.")
        return [{"name": name, "was": str(entry.get("was") or name)} for name, entry in zip(names, entries)]

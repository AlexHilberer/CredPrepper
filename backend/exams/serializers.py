from django.db.models import Count
from rest_framework import serializers

from .models import ContextPanel, Exam, Provider, Question

NO_CONTEXT = "none"
NO_AREA = "none"


class ProviderSerializer(serializers.ModelSerializer):
    exam_count = serializers.IntegerField(read_only=True)
    question_count = serializers.IntegerField(read_only=True)
    logo_url = serializers.SerializerMethodField()

    class Meta:
        model = Provider
        fields = ["slug", "name", "website_url", "logo_url", "exam_count", "question_count"]

    def get_logo_url(self, provider):
        return provider.logo.url if provider.logo else None


class ExamSerializer(serializers.ModelSerializer):
    question_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Exam
        fields = ["slug", "code", "title", "question_count", "is_retired"]


class ExamWithProviderSerializer(ExamSerializer):
    provider = serializers.SlugRelatedField(slug_field="slug", read_only=True)
    provider_name = serializers.CharField(source="provider.name", read_only=True)

    class Meta(ExamSerializer.Meta):
        fields = ExamSerializer.Meta.fields + ["provider", "provider_name"]


class ExamDetailSerializer(serializers.ModelSerializer):
    provider = ProviderSerializer(read_only=True)
    question_count = serializers.IntegerField(read_only=True)
    areas = serializers.SerializerMethodField()
    contexts = serializers.SerializerMethodField()

    class Meta:
        model = Exam
        fields = ["slug", "code", "title", "description", "official_url", "question_count", "is_retired", "provider", "areas", "contexts"]

    def get_areas(self, exam):
        areas = [{"id": area.id, "name": area.name, "count": area.count} for area in exam.areas.annotate(count=Count("questions"))]
        unassigned = exam.questions.filter(area=None).count()
        return areas + ([{"id": NO_AREA, "name": "", "count": unassigned}] if unassigned else [])

    def get_contexts(self, exam):
        counts = dict(exam.questions.values_list("panel__kind").annotate(count=Count("id")).order_by())
        kinds = [*ContextPanel.Kind.values, NO_CONTEXT]
        return [{"kind": kind, "count": counts.get(None if kind == NO_CONTEXT else kind, 0)} for kind in kinds]


class ContextPanelSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContextPanel
        fields = ["id", "kind", "title", "html", "markdown"]


class QuestionSerializer(serializers.ModelSerializer):
    panel = ContextPanelSerializer(read_only=True)
    area = serializers.SlugRelatedField(slug_field="name", read_only=True)

    class Meta:
        model = Question
        fields = ["number", "type", "status", "area", "stem", "explanation", "answer_text", "payload", "flags", "panel"]

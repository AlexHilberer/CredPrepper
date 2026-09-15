from django.db.models import Count
from rest_framework import serializers

from .models import ContextPanel, Exam, Provider, Question

NO_CONTEXT = "none"


class ProviderSerializer(serializers.ModelSerializer):
    exam_count = serializers.IntegerField(read_only=True)
    question_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Provider
        fields = ["slug", "name", "exam_count", "question_count"]


class ExamSerializer(serializers.ModelSerializer):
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
    topics = serializers.SerializerMethodField()
    contexts = serializers.SerializerMethodField()

    class Meta:
        model = Exam
        fields = ["slug", "code", "title", "question_count", "is_retired", "provider", "topics", "contexts"]

    def get_topics(self, exam):
        rows = exam.questions.values("topic").annotate(count=Count("id")).order_by("topic")
        return [{"name": row["topic"], "count": row["count"]} for row in rows]

    def get_contexts(self, exam):
        counts = dict(exam.questions.values_list("panel__kind").annotate(count=Count("id")).order_by())
        kinds = [*ContextPanel.Kind.values, NO_CONTEXT]
        return [{"kind": kind, "count": counts.get(None if kind == NO_CONTEXT else kind, 0)} for kind in kinds]


class ContextPanelSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContextPanel
        fields = ["kind", "ref", "title", "html"]


class QuestionSerializer(serializers.ModelSerializer):
    panel = ContextPanelSerializer(read_only=True)

    class Meta:
        model = Question
        fields = ["number", "type", "status", "topic", "stem", "explanation", "answer_text", "payload", "flags", "panel"]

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
    type_counts = serializers.SerializerMethodField()
    status_counts = serializers.SerializerMethodField()
    panels = serializers.SerializerMethodField()
    can_maintain = serializers.SerializerMethodField()

    class Meta:
        model = Exam
        fields = [
            "slug", "code", "title", "description", "official_url", "question_count", "is_retired", "provider",
            "areas", "contexts", "type_counts", "status_counts", "panels", "can_maintain",
        ]

    def get_can_maintain(self, exam):
        return self.context["permissions"].can_maintain(exam.id)

    def scoped_questions(self, exam):
        questions = exam.questions.all()
        return questions.filter(status=Question.Status.VERIFIED) if self.context.get("verified_only") else questions

    def count_by(self, exam, field):
        return dict(self.scoped_questions(exam).values_list(field).annotate(count=Count("id")).order_by())

    def get_areas(self, exam):
        counts = self.count_by(exam, "area")
        areas = [{"id": area.id, "name": area.name, "count": counts.get(area.id, 0)} for area in exam.areas.all()]
        return areas + ([{"id": NO_AREA, "name": "", "count": counts[None]}] if counts.get(None) else [])

    def get_type_counts(self, exam):
        return self.count_by(exam, "type")

    def get_status_counts(self, exam):
        counts = dict(exam.questions.values_list("status").annotate(count=Count("id")).order_by())
        return {status: counts.get(status, 0) for status in Question.Status.values}

    def get_panels(self, exam):
        return [{"id": panel.id, "kind": panel.kind, "title": panel.title} for panel in exam.panels.order_by("kind", "title")]

    def get_contexts(self, exam):
        counts = self.count_by(exam, "panel__kind")
        kinds = [*ContextPanel.Kind.values, NO_CONTEXT]
        return [{"kind": kind, "count": counts.get(None if kind == NO_CONTEXT else kind, 0)} for kind in kinds]


class ContextPanelSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContextPanel
        fields = ["id", "kind", "title", "html", "markdown"]


class QuestionSerializer(serializers.ModelSerializer):
    panel = ContextPanelSerializer(read_only=True)
    area = serializers.SlugRelatedField(slug_field="name", read_only=True)
    area_id = serializers.IntegerField(read_only=True)
    created_by = serializers.SlugRelatedField(slug_field="username", read_only=True)
    verified_by = serializers.SlugRelatedField(slug_field="username", read_only=True)
    can_edit = serializers.SerializerMethodField()
    can_delete = serializers.SerializerMethodField()
    can_verify = serializers.SerializerMethodField()

    class Meta:
        model = Question
        fields = [
            "id", "number", "type", "status", "area", "area_id", "stem", "explanation", "answer_text", "payload", "flags", "panel",
            "created_by", "verified_by", "verified_at", "can_edit", "can_delete", "can_verify",
        ]

    def get_can_edit(self, question):
        return self.context["permissions"].can_edit_question(question)

    def get_can_delete(self, question):
        return self.context["permissions"].can_maintain(question.exam_id)

    get_can_verify = get_can_delete


class ReviewQuestionSerializer(QuestionSerializer):
    exam_slug = serializers.CharField(source="exam.slug", read_only=True)
    exam_code = serializers.CharField(source="exam.code", read_only=True)
    provider_slug = serializers.CharField(source="exam.provider.slug", read_only=True)

    class Meta(QuestionSerializer.Meta):
        fields = QuestionSerializer.Meta.fields + ["exam_slug", "exam_code", "provider_slug"]


class ExamUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Exam
        fields = ["description", "official_url", "is_retired"]

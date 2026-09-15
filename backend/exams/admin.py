from django.contrib import admin

from .models import ContextPanel, Exam, Provider, Question


@admin.register(Provider)
class ProviderAdmin(admin.ModelAdmin):
    list_display = ["name", "slug"]


@admin.register(Exam)
class ExamAdmin(admin.ModelAdmin):
    list_display = ["code", "title", "provider", "question_count", "is_retired"]
    list_editable = ["is_retired"]
    list_filter = ["provider", "is_retired"]
    search_fields = ["code", "title"]


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ["exam", "number", "type", "topic", "status"]
    list_display_links = ["number"]
    list_editable = ["status"]
    list_filter = ["status", "type", "exam__provider", "exam"]
    search_fields = ["exam__code", "stem"]
    raw_id_fields = ["panel"]


@admin.register(ContextPanel)
class ContextPanelAdmin(admin.ModelAdmin):
    list_display = ["exam", "ref", "kind", "title"]
    list_filter = ["kind"]

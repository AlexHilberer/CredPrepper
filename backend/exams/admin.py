from django.contrib import admin
from django.db.models import Count

from .models import Area, ContextPanel, Exam, Provider, Question


@admin.register(Provider)
class ProviderAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "website_url"]
    prepopulated_fields = {"slug": ["name"]}


class AreaInline(admin.TabularInline):
    model = Area
    extra = 1
    fields = ["position", "name"]


@admin.register(Exam)
class ExamAdmin(admin.ModelAdmin):
    list_display = ["code", "title", "provider", "question_count", "is_retired"]
    list_editable = ["is_retired"]
    list_filter = ["provider", "is_retired"]
    search_fields = ["code", "title"]
    prepopulated_fields = {"slug": ["code"]}
    fields = ["provider", "code", "slug", "title", "is_retired", "official_url", "description"]
    inlines = [AreaInline]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(question_count=Count("questions"))

    @admin.display(ordering="question_count")
    def question_count(self, exam):
        return exam.question_count


@admin.register(Area)
class AreaAdmin(admin.ModelAdmin):
    list_display = ["name", "exam", "position"]
    list_filter = ["exam__provider"]
    search_fields = ["name", "exam__code"]


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ["exam", "number", "type", "area", "status", "created_by", "created_at"]
    list_display_links = ["number"]
    list_editable = ["status"]
    list_filter = ["status", "type", "exam__provider", "exam"]
    list_select_related = ["exam", "area", "created_by"]
    search_fields = ["exam__code", "stem"]
    autocomplete_fields = ["area"]
    raw_id_fields = ["panel"]
    readonly_fields = ["created_by", "created_at"]


@admin.register(ContextPanel)
class ContextPanelAdmin(admin.ModelAdmin):
    list_display = ["exam", "ref", "kind", "title", "created_by"]
    list_filter = ["kind"]
    search_fields = ["title", "exam__code"]

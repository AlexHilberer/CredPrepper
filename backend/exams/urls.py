"""The API: every area contributes its own routes (see each area's urls.py). Everything lives under /api."""

from django.urls import include, path

urlpatterns = [
    path("", include("exams.accounts.urls")),
    path("", include("exams.catalog.urls")),
    path("", include("exams.questions.urls")),
    path("", include("exams.practice.urls")),
    path("", include("exams.imports.urls")),
    path("", include("exams.exports.urls")),
    path("", include("exams.assistants.urls")),
    path("", include("exams.admin_api.urls")),
    path("", include("exams.media.urls")),
]

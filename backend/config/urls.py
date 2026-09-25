from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.urls import include, path, re_path
from django.views.static import serve

from exams.uploads import serve_upload

urlpatterns = [
    path("api/", include("exams.urls")),
    re_path(r"^media/(?P<path>.*)$", login_required(serve), {"document_root": settings.MEDIA_ROOT}),
    re_path(r"^uploads/(?P<path>.*)$", serve_upload),
]

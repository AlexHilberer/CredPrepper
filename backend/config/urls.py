from django.urls import include, path, re_path

from exams.blobs import serve_export, serve_media, serve_upload
from exams.spa import spa_index

urlpatterns = [
    path("api/", include("exams.urls")),
    re_path(r"^api/media/(?P<path>.*)$", serve_media),
    re_path(r"^api/uploads/(?P<path>.*)$", serve_upload),
    path("api/exports/<slug:provider>/<slug:exam>/<slug:key>.pdf", serve_export),
    re_path(r"^media/(?P<path>.*)$", serve_media),
    re_path(r"^uploads/(?P<path>.*)$", serve_upload),
    path("exports/<slug:provider>/<slug:exam>/<slug:key>.pdf", serve_export),
    re_path(r"^(?!api/|media/|uploads/|exports/).*$", spa_index),
]

from django.urls import include, path, re_path

from exams.blobs import serve_media, serve_upload
from exams.export_proxy import export_proxy
from exams.spa import spa_index

urlpatterns = [
    path("api/", include("exams.urls")),
    re_path(r"^media/(?P<path>.*)$", serve_media),
    re_path(r"^uploads/(?P<path>.*)$", serve_upload),
    re_path(r"^export/(?P<path>.*)$", export_proxy),
    re_path(r"^(?!api/|media/|uploads/|export/).*$", spa_index),
]

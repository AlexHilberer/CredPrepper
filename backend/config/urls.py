from django.urls import include, path, re_path

from exams.media.blobs import serve_export, serve_import_image, serve_import_page, serve_media, serve_upload

# Everything lives under /api: the Static Web App only forwards that prefix to this app.
urlpatterns = [
    path("api/", include("exams.urls")),
    re_path(r"^api/media/(?P<path>.*)$", serve_media),
    re_path(r"^api/uploads/(?P<path>.*)$", serve_upload),
    re_path(r"^api/imports/(?P<job_id>[0-9a-f]+)/images/(?P<name>[0-9a-f]+\.[a-z]+)$", serve_import_image),
    re_path(r"^api/imports/(?P<job_id>[0-9a-f]+)/pages/(?P<number>[0-9]{1,4})/$", serve_import_page),
    path("api/exports/<slug:provider>/<slug:exam>/<slug:key>.pdf", serve_export),
]

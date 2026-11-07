from django.urls import path, re_path

from exams.media import blobs, uploads

urlpatterns = [
    path("uploads/", uploads.ImageUploadView.as_view()),
    path("crop-source/", uploads.CropSourceView.as_view()),
    re_path(r"^media/(?P<path>.*)$", blobs.serve_media),
    re_path(r"^uploads/(?P<path>.*)$", blobs.serve_upload),
    re_path(r"^imports/(?P<job_id>[0-9a-f]+)/images/(?P<name>[0-9a-f]+\.[a-z]+)$", blobs.serve_import_image),
    re_path(r"^imports/(?P<job_id>[0-9a-f]+)/pages/(?P<number>[0-9]{1,4})/$", blobs.serve_import_page),
    path("exports/<slug:provider>/<slug:exam>/<slug:key>.pdf", blobs.serve_export),
]

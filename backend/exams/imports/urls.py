from django.urls import path

from exams.imports.jobs import item_views, upload_views, views

urlpatterns = [
    path("imports/", views.ImportList.as_view()),
    path("imports/<str:job_id>/", views.ImportDetail.as_view()),
    path("imports/<str:job_id>/pieces/<str:index>/", upload_views.ImportPiece.as_view()),
    path("imports/<str:job_id>/complete/", upload_views.ImportComplete.as_view()),
    path("imports/<str:job_id>/start/", views.ImportStart.as_view()),
    path("imports/<str:job_id>/exam/", views.ImportExam.as_view()),
    path("imports/<str:job_id>/retry/", views.ImportRetry.as_view()),
    path("imports/<str:job_id>/commit/", views.ImportCommit.as_view()),
    path("imports/<str:job_id>/items/", item_views.ImportItems.as_view()),
    path("imports/<str:job_id>/items/<str:index>/", item_views.ImportItemDetail.as_view()),
    path("imports/<str:job_id>/items/<str:index>/decision/", item_views.ImportItemDecision.as_view()),
    path("imports/<str:job_id>/bulk/", item_views.ImportBulk.as_view()),
]

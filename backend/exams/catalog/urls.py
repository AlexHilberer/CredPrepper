from django.urls import path

from exams.catalog import area_views, views

urlpatterns = [
    path("health/", views.health),
    path("providers/", views.ProviderList.as_view()),
    path("providers/<slug:slug>/", views.ProviderDetail.as_view()),
    path("providers/<slug:slug>/exams/", views.ProviderExamList.as_view()),
    path("exams/", views.ExamList.as_view()),
    path("exams/<slug:slug>/", views.ExamDetail.as_view()),
    path("exams/<slug:slug>/areas/", area_views.ExamAreas.as_view()),
    path("exams/<slug:slug>/questions/area/", area_views.AssignArea.as_view()),
]

from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.health),
    path("providers/", views.ProviderList.as_view()),
    path("providers/<slug:slug>/exams/", views.ProviderExamList.as_view()),
    path("exams/", views.ExamList.as_view()),
    path("exams/<slug:slug>/", views.ExamDetail.as_view()),
    path("exams/<slug:slug>/questions/", views.ExamQuestionList.as_view()),
]

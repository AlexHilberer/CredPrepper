from django.urls import path

from exams.practice import views

urlpatterns = [
    path("exams/<slug:slug>/progress/", views.ProgressView.as_view()),
    path("exams/<slug:slug>/progress/answers/", views.ProgressAnswersView.as_view()),
    path("exams/<slug:slug>/exam/", views.ExamStartView.as_view()),
    path("exams/<slug:slug>/attempts/", views.AttemptListView.as_view()),
    path("exams/<slug:slug>/attempts/<str:attempt_id>/", views.AttemptDetailView.as_view()),
]

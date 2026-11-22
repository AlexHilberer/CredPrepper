from django.urls import path

from exams.practice import study_views, views

urlpatterns = [
    path("exams/<slug:slug>/progress/", views.ProgressView.as_view()),
    path("exams/<slug:slug>/progress/answers/", views.ProgressAnswersView.as_view()),
    path("exams/<slug:slug>/study/", study_views.StudyView.as_view()),
    path("exams/<slug:slug>/study/results/", study_views.StudyResultsView.as_view()),
    path("exams/<slug:slug>/study/tags/", study_views.StudyTagsView.as_view()),
    path("exams/<slug:slug>/study/tags/rename/", study_views.TagRenameView.as_view()),
    path("exams/<slug:slug>/study/<int:number>/", study_views.StudyQuestionView.as_view()),
    path("exams/<slug:slug>/exam/", views.ExamStartView.as_view()),
    path("exams/<slug:slug>/attempts/", views.AttemptListView.as_view()),
    path("exams/<slug:slug>/attempts/<str:attempt_id>/", views.AttemptDetailView.as_view()),
]

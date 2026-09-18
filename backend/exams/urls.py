from django.urls import path

from . import auth_views, uploads, views

urlpatterns = [
    path("health/", views.health),
    path("auth/csrf/", auth_views.CsrfView.as_view()),
    path("auth/login/", auth_views.LoginView.as_view()),
    path("auth/logout/", auth_views.LogoutView.as_view()),
    path("auth/me/", auth_views.MeView.as_view()),
    path("providers/", views.ProviderList.as_view()),
    path("providers/<slug:slug>/exams/", views.ProviderExamList.as_view()),
    path("exams/", views.ExamList.as_view()),
    path("exams/<slug:slug>/", views.ExamDetail.as_view()),
    path("exams/<slug:slug>/questions/", views.ExamQuestionList.as_view()),
    path("questions/<int:pk>/", views.QuestionDetail.as_view()),
    path("questions/<int:pk>/verify/", views.QuestionVerify.as_view()),
    path("review/", views.ReviewList.as_view()),
    path("uploads/", uploads.ImageUploadView.as_view()),
]

from django.urls import path

from . import admin_api, auth_views, entra, export_views, practice_views, question_views, uploads, views

urlpatterns = [
    path("health/", views.health),
    path("auth/config/", auth_views.ConfigView.as_view()),
    path("auth/entra/login/", entra.EntraLoginView.as_view()),
    path("auth/entra/callback/", entra.EntraCallbackView.as_view()),
    path("auth/csrf/", auth_views.CsrfView.as_view()),
    path("auth/login/", auth_views.LoginView.as_view()),
    path("auth/logout/", auth_views.LogoutView.as_view()),
    path("auth/me/", auth_views.MeView.as_view()),
    path("auth/profile/", auth_views.ProfileView.as_view()),
    path("auth/preferences/", auth_views.PreferencesView.as_view()),
    path("admin/stats/", admin_api.StatsView.as_view()),
    path("providers/", views.ProviderList.as_view()),
    path("providers/<slug:slug>/", views.ProviderDetail.as_view()),
    path("providers/<slug:slug>/exams/", views.ProviderExamList.as_view()),
    path("exams/", views.ExamList.as_view()),
    path("exams/<slug:slug>/", views.ExamDetail.as_view()),
    path("exams/<slug:slug>/progress/", practice_views.ProgressView.as_view()),
    path("exams/<slug:slug>/exports/", export_views.ExamExports.as_view()),
    path("exams/<slug:slug>/exports/refresh/", export_views.ExamExportRefresh.as_view()),
    path("admin/exports/", export_views.AdminExports.as_view()),
    path("admin/exports/refresh/", export_views.AdminExportsRefresh.as_view()),
    path("exams/<slug:slug>/questions/", question_views.ExamQuestionList.as_view()),
    path("questions/<str:pk>/", question_views.QuestionDetail.as_view()),
    path("questions/<str:pk>/verify/", question_views.QuestionVerify.as_view()),
    path("review/", question_views.ReviewList.as_view()),
    path("uploads/", uploads.ImageUploadView.as_view()),
    path("users/", admin_api.UserList.as_view()),
    path("users/<str:pk>/", admin_api.UserUpdate.as_view()),
]

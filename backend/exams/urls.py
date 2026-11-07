from django.urls import path

from exams.accounts import auth_views, entra, user_admin
from exams.admin_api import activity_log, stats
from exams.assistants.mcp_data import connections as assistant_views
from exams.assistants.question_helper import views as question_helper_views
from exams.assistants.voice import views as voice_views
from exams.catalog import area_views, views
from exams.exports import views as export_views
from exams.imports.jobs import item_views as import_items
from exams.imports.jobs import upload_views as import_uploads
from exams.imports.jobs import views as import_views
from exams.media import uploads
from exams.practice import views as practice_views
from exams.questions import flag_views, panel_views, question_views, review_views, similar_views, trash_views

urlpatterns = [
    path("health/", views.health),
    path("auth/config/", auth_views.ConfigView.as_view()),
    path("auth/entra/login/", entra.EntraLoginView.as_view()),
    path("auth/entra/callback/", entra.EntraCallbackView.as_view()),
    path("auth/csrf/", auth_views.CsrfView.as_view()),
    path("auth/login/", auth_views.LoginView.as_view()),
    path("auth/logout/", auth_views.LogoutView.as_view()),
    path("auth/me/", auth_views.MeView.as_view()),
    path("auth/badges/", flag_views.BadgesView.as_view()),
    path("auth/profile/", auth_views.ProfileView.as_view()),
    path("auth/preferences/", auth_views.PreferencesView.as_view()),
    path("auth/assistants/", assistant_views.Assistants.as_view()),
    path("auth/assistants/<str:client_id>/", assistant_views.AssistantDetail.as_view()),
    path("admin/activity/", activity_log.ActivityLog.as_view()),
    path("admin/stats/", stats.StatsView.as_view()),
    path("admin/deleted/", trash_views.DeletedItems.as_view()),
    path("admin/deleted/questions/<str:question_id>/", trash_views.DeletedQuestion.as_view()),
    path("admin/deleted/restore/", trash_views.RestoreItem.as_view()),
    path("admin/deleted/purge/", trash_views.PurgeItem.as_view()),
    path("providers/", views.ProviderList.as_view()),
    path("providers/<slug:slug>/", views.ProviderDetail.as_view()),
    path("providers/<slug:slug>/exams/", views.ProviderExamList.as_view()),
    path("exams/", views.ExamList.as_view()),
    path("exams/<slug:slug>/", views.ExamDetail.as_view()),
    path("exams/<slug:slug>/areas/", area_views.ExamAreas.as_view()),
    path("exams/<slug:slug>/panels/", panel_views.ExamPanels.as_view()),
    path("exams/<slug:slug>/panels/<str:panel_id>/", panel_views.ExamPanelDetail.as_view()),
    path("exams/<slug:slug>/questions/area/", area_views.AssignArea.as_view()),
    path("exams/<slug:slug>/progress/", practice_views.ProgressView.as_view()),
    path("exams/<slug:slug>/progress/answers/", practice_views.ProgressAnswersView.as_view()),
    path("exams/<slug:slug>/exam/", practice_views.ExamStartView.as_view()),
    path("exams/<slug:slug>/attempts/", practice_views.AttemptListView.as_view()),
    path("exams/<slug:slug>/attempts/<str:attempt_id>/", practice_views.AttemptDetailView.as_view()),
    path("exams/<slug:slug>/exports/", export_views.ExamExports.as_view()),
    path("exams/<slug:slug>/exports/refresh/", export_views.ExamExportRefresh.as_view()),
    path("admin/exports/", export_views.AdminExports.as_view()),
    path("admin/exports/refresh/", export_views.AdminExportsRefresh.as_view()),
    path("helper/turn/", question_helper_views.QuestionHelperTurn.as_view()),
    path("exams/<slug:slug>/helper/turn/", question_helper_views.QuestionHelperTurn.as_view()),
    path("exams/<slug:slug>/questions/similar/", similar_views.SimilarQuestions.as_view()),
    path("exams/<slug:slug>/questions/", question_views.ExamQuestionList.as_view()),
    path("questions/<str:pk>/", question_views.QuestionDetail.as_view()),
    path("questions/<str:pk>/verify/", question_views.QuestionVerify.as_view()),
    path("questions/<str:pk>/accept/", question_views.QuestionAccept.as_view()),
    path("questions/<str:pk>/flags/", flag_views.QuestionFlags.as_view()),
    path("flags/mine/", flag_views.MyFlags.as_view()),
    path("flags/seen/", flag_views.FlagsSeen.as_view()),
    path("flags/<str:exam_slug>/<str:flag_id>/", flag_views.FlagDetail.as_view()),
    path("flags/<str:exam_slug>/<str:flag_id>/resolve/", flag_views.FlagResolve.as_view()),
    path("review/flags/", flag_views.ReviewFlags.as_view()),
    path("questions/<str:pk>/retire/", question_views.QuestionRetire.as_view()),
    path("review/", review_views.ReviewList.as_view()),
    path("imports/", import_views.ImportList.as_view()),
    path("imports/<str:job_id>/", import_views.ImportDetail.as_view()),
    path("imports/<str:job_id>/pieces/<str:index>/", import_uploads.ImportPiece.as_view()),
    path("imports/<str:job_id>/complete/", import_uploads.ImportComplete.as_view()),
    path("imports/<str:job_id>/start/", import_views.ImportStart.as_view()),
    path("imports/<str:job_id>/exam/", import_views.ImportExam.as_view()),
    path("imports/<str:job_id>/retry/", import_views.ImportRetry.as_view()),
    path("imports/<str:job_id>/commit/", import_views.ImportCommit.as_view()),
    path("imports/<str:job_id>/items/", import_items.ImportItems.as_view()),
    path("imports/<str:job_id>/items/<str:index>/", import_items.ImportItemDetail.as_view()),
    path("imports/<str:job_id>/items/<str:index>/decision/", import_items.ImportItemDecision.as_view()),
    path("imports/<str:job_id>/bulk/", import_items.ImportBulk.as_view()),
    path("voice/turn/", voice_views.VoiceTurn.as_view()),
    path("uploads/", uploads.ImageUploadView.as_view()),
    path("users/", user_admin.UserList.as_view()),
    path("users/<str:pk>/", user_admin.UserUpdate.as_view()),
]

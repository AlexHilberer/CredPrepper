from django.urls import path

from exams.admin_api import activity_log, backups, hidden_questions, stats

urlpatterns = [
    path("admin/activity/", activity_log.ActivityLog.as_view()),
    path("admin/backups/", backups.BackupsView.as_view()),
    path("admin/backups/<str:stamp>/", backups.BackupView.as_view()),
    path("admin/backups/<str:stamp>/download/", backups.BackupDownloadView.as_view()),
    path("admin/hidden-questions/", hidden_questions.HiddenQuestions.as_view()),
    path("admin/stats/", stats.StatsView.as_view()),
]

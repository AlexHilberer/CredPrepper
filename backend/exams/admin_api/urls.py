from django.urls import path

from exams.admin_api import activity_log, stats

urlpatterns = [
    path("admin/activity/", activity_log.ActivityLog.as_view()),
    path("admin/stats/", stats.StatsView.as_view()),
]

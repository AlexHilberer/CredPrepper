from django.urls import path

from exams.questions import (
    browse_views,
    check_list_views,
    check_views,
    flag_views,
    panel_views,
    question_views,
    similar_views,
    trash_views,
)

urlpatterns = [
    path("auth/badges/", flag_views.BadgesView.as_view()),
    path("exams/<slug:slug>/panels/", panel_views.ExamPanels.as_view()),
    path("exams/<slug:slug>/panels/<str:panel_id>/", panel_views.ExamPanelDetail.as_view()),
    path("exams/<slug:slug>/questions/similar/", similar_views.SimilarQuestions.as_view()),
    path("exams/<slug:slug>/questions/", question_views.ExamQuestionList.as_view()),
    path("questions/browse/", browse_views.BrowseQuestions.as_view()),
    path("questions/<str:pk>/", question_views.QuestionDetail.as_view()),
    path("questions/<str:pk>/verify/", question_views.QuestionVerify.as_view()),
    path("questions/<str:pk>/restore/", question_views.QuestionRestore.as_view()),
    path("questions/<str:pk>/accept/", question_views.QuestionAccept.as_view()),
    path("questions/<str:pk>/retire/", question_views.QuestionRetire.as_view()),
    path("questions/<str:pk>/check/", check_views.QuestionCheck.as_view()),
    path("exams/<slug:slug>/checks/", check_views.ExamChecks.as_view()),
    path("checks/selected/", check_list_views.CheckSelected.as_view()),
    path("questions/<str:pk>/flags/", flag_views.QuestionFlags.as_view()),
    path("flags/mine/", flag_views.MyFlags.as_view()),
    path("flags/seen/", flag_views.FlagsSeen.as_view()),
    path("flags/<str:exam_slug>/<str:flag_id>/", flag_views.FlagDetail.as_view()),
    path("flags/<str:exam_slug>/<str:flag_id>/resolve/", flag_views.FlagResolve.as_view()),
    path("review/flags/", flag_views.ReviewFlags.as_view()),
    path("admin/deleted/", trash_views.DeletedItems.as_view()),
    path("admin/deleted/questions/<str:question_id>/", trash_views.DeletedQuestion.as_view()),
    path("admin/deleted/restore/", trash_views.RestoreItem.as_view()),
    path("admin/deleted/purge/", trash_views.PurgeItem.as_view()),
]

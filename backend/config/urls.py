from django.urls import include, path

# Everything lives under /api: the Static Web App only forwards that prefix to this app.
urlpatterns = [path("api/", include("exams.urls"))]

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Exam, Profile, Question
from .permissions import Permissions, display_name, role_of
from .preferences import preferences_of, validate_preferences


def user_data(user):
    permissions = Permissions(user)
    profile, _ = Profile.objects.get_or_create(user=user)
    return {
        "username": user.username,
        "display_name": display_name(user),
        "role": role_of(user),
        "is_admin": permissions.is_admin,
        "maintained_exams": list(Exam.objects.filter(id__in=permissions.maintained_exam_ids).order_by("slug").values_list("slug", flat=True)),
        "review_count": Question.objects.filter(status=Question.Status.UNVERIFIED, exam__in=permissions.maintained_exams()).count(),
        "preferences": preferences_of(profile),
    }


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response(status=204)


# DRF exempts views from CSRF; login must not be, or other sites could log users in.
@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        if settings.AUTH_MODE == "entra":
            return Response({"detail": "Password sign-in is disabled. Sign in with Microsoft."}, status=403)
        user = authenticate(request, username=request.data.get("username", ""), password=request.data.get("password", ""))
        if user is None:
            return Response({"detail": "Invalid username or password."}, status=400)
        login(request, user)
        return Response(user_data(user))


class ConfigView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"auth_mode": settings.AUTH_MODE})


class LogoutView(APIView):
    def post(self, request):
        logout(request)
        return Response(status=204)


class MeView(APIView):
    def get(self, request):
        return Response(user_data(request.user))


class PreferencesView(APIView):
    def patch(self, request):
        profile, _ = Profile.objects.get_or_create(user=request.user)
        profile.preferences = {**profile.preferences, **validate_preferences(request.data)}
        profile.save(update_fields=["preferences"])
        return Response(preferences_of(profile))

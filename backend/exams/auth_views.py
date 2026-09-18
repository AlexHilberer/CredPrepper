from django.contrib.auth import authenticate, login, logout
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Exam
from .permissions import Permissions, role_of


def user_data(user):
    permissions = Permissions(user)
    return {
        "username": user.username,
        "role": role_of(user),
        "is_admin": permissions.is_admin,
        "maintained_exams": list(Exam.objects.filter(id__in=permissions.maintained_exam_ids).order_by("slug").values_list("slug", flat=True)),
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
        user = authenticate(request, username=request.data.get("username", ""), password=request.data.get("password", ""))
        if user is None:
            return Response({"detail": "Invalid username or password."}, status=400)
        login(request, user)
        return Response(user_data(user))


class LogoutView(APIView):
    def post(self, request):
        logout(request)
        return Response(status=204)


class MeView(APIView):
    def get(self, request):
        return Response(user_data(request.user))

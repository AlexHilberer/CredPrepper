from urllib.parse import urlencode

import msal
from django.conf import settings
from django.contrib.auth import get_user_model, login
from django.db import transaction
from django.http import HttpResponseRedirect
from django.http import Http404
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from .models import Profile

CALLBACK_PATH = "/api/auth/entra/callback/"
FLOW_SESSION_KEY = "entra_flow"


def build_client():
    return msal.ConfidentialClientApplication(
        settings.ENTRA_CLIENT_ID,
        client_credential=settings.ENTRA_CLIENT_SECRET,
        authority=f"https://login.microsoftonline.com/{settings.ENTRA_TENANT_ID}",
    )


def redirect_uri():
    return f"{settings.PUBLIC_URL}{CALLBACK_PATH}"


def failure(message):
    return HttpResponseRedirect(f"{settings.PUBLIC_URL}/?{urlencode({'auth_error': message})}")


def email_of(claims):
    return (claims.get("email") or claims.get("preferred_username") or "").lower()


def unique_username(base, oid):
    users = get_user_model().objects
    return base if base and not users.filter(username__iexact=base).exists() else oid


@transaction.atomic
def register_or_update(claims):
    """The first sign-in registers the person as a user; later sign-ins keep their role."""
    oid, email = claims["oid"], email_of(claims)
    profile = Profile.objects.select_related("user").filter(entra_oid=oid).first()
    if profile is None:
        user = get_user_model().objects.create(username=unique_username(email, oid), email=email, first_name=claims.get("name", "")[:150])
        user.set_unusable_password()
        user.save()
        profile = Profile.objects.update_or_create(user=user, defaults={"entra_oid": oid})[0]
    else:
        profile.user.email, profile.user.first_name = email, claims.get("name", "")[:150]
        profile.user.save(update_fields=["email", "first_name"])
    if email and email in settings.ENTRA_ADMIN_EMAILS and profile.role != Profile.Role.ADMIN:
        profile.role = Profile.Role.ADMIN
        profile.save(update_fields=["role"])
    return profile.user


class EntraView(APIView):
    permission_classes = [AllowAny]

    def initial(self, request, *args, **kwargs):
        if settings.AUTH_MODE != "entra":
            raise Http404
        super().initial(request, *args, **kwargs)


class EntraLoginView(EntraView):
    def get(self, request):
        flow = build_client().initiate_auth_code_flow(scopes=[], redirect_uri=redirect_uri())
        request.session[FLOW_SESSION_KEY] = flow
        return HttpResponseRedirect(flow["auth_uri"])


class EntraCallbackView(EntraView):
    def get(self, request):
        flow = request.session.pop(FLOW_SESSION_KEY, None)
        if flow is None:
            return failure("The sign-in expired. Please try again.")
        try:
            result = build_client().acquire_token_by_auth_code_flow(flow, request.GET.dict())
        except ValueError:
            return failure("The sign-in response did not match the request. Please try again.")
        claims = result.get("id_token_claims")
        if not claims or "oid" not in claims:
            return failure(result.get("error_description", "Microsoft did not sign you in.").splitlines()[0])
        login(request, register_or_update(claims))
        return HttpResponseRedirect(f"{settings.PUBLIC_URL}/")

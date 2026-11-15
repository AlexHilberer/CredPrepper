from urllib.parse import urlencode

import msal
from django.conf import settings
from django.http import Http404, HttpResponseRedirect
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from exams.accounts.admin_promotion import promotes_to_admin
from exams.accounts.local_auth import login
from exams.store import users as user_store
from exams.store.records import User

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
    return base if base and user_store.find_user(base) is None else oid


def register_or_update(claims):
    """The first sign-in registers the person as a user; later sign-ins keep their role."""
    oid, email, name = claims["oid"], email_of(claims), claims.get("name", "")[:150]
    user = user_store.get_user(oid)
    if user is None:
        user = User(id=oid, username=unique_username(email, oid), entra_oid=oid)
    user.email, user.display_name = email, name
    if promotes_to_admin(oid, email):
        user.role = "admin"
    user_store.save_user(user)
    return user


class EntraView(APIView):
    permission_classes = [AllowAny]

    def initial(self, request, *args, **kwargs):
        if settings.AUTH_MODE not in ("entra", "both"):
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

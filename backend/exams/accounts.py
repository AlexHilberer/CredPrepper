import base64
import binascii
import hmac
import json
from datetime import datetime, timedelta, timezone
from functools import wraps
from uuid import uuid4

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.http import HttpResponseRedirect
from django.middleware.csrf import rotate_token
from django.utils.functional import SimpleLazyObject
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import SAFE_METHODS

from .store import catalog
from .store.records import User

SESSION_KEY = "user_id"
LOCAL_PREFIX = "local-"
SWA_PREFIX = "swa-"
PRINCIPAL_HEADER = "x-ms-client-principal"
GUARD_HEADER, GUARD_VALUE = "X-Requested-With", "CertPrepper"


class Anonymous:
    id = ""
    username = ""
    role = "user"
    is_admin = False
    is_authenticated = False
    is_active = False
    maintained_exams = ()


class ServiceUser:
    """The PDF workers: they read everything and may only ask for exports to be queued."""

    id = "service"
    username = "export-service"
    shown_name = "Export service"
    display_name = ""
    email = ""
    role = "admin"
    preferences = {}
    maintained_exams = ()
    is_admin = True
    is_authenticated = True
    is_active = True


def service_user(request):
    token = settings.EXPORT_SERVICE_TOKEN
    expected = f"Bearer {token}".encode()
    if not token or not hmac.compare_digest(request.headers.get("Authorization", "").encode(), expected):
        return None
    is_allowed = request.method in ("GET", "HEAD") or request.path == "/api/admin/exports/refresh/"
    return ServiceUser() if is_allowed else None


def principal_of(request):
    """The signed-in person as Static Web Apps reports it; only trustworthy because the API is reachable through the Static Web App alone."""
    try:
        return json.loads(base64.b64decode(request.headers.get(PRINCIPAL_HEADER, ""), validate=True))
    except (binascii.Error, ValueError):
        return None


SEEN_INTERVAL = timedelta(minutes=15)


def mark_seen(user):
    """Record activity; throttled so a busy session does not write on every request. Returns whether the user changed."""
    now = datetime.now(timezone.utc)
    if user.last_seen_at and now - datetime.fromisoformat(user.last_seen_at) < SEEN_INTERVAL:
        return False
    user.last_seen_at = now.isoformat()
    return True


def record_activity(user):
    """Store only the activity time, so a role changed meanwhile is kept."""
    last_seen_at = user.last_seen_at
    catalog.update_user(user.id, lambda stored: setattr(stored, "last_seen_at", last_seen_at))


def swa_user(request):
    """The first sign-in registers the person as a user; admin addresses are promoted at sign-in, never demoted."""
    principal = principal_of(request)
    if not isinstance(principal, dict) or principal.get("identityProvider") != "aad" or not principal.get("userId") or not principal.get("userDetails"):
        return None
    user_id, email = f"{SWA_PREFIX}{principal['userId']}", principal["userDetails"].lower()
    user = catalog.get_user(user_id)
    is_new = user is None
    if is_new:
        user = User(id=user_id, username=email if catalog.find_user(email) is None else user_id)
    is_promoted = email in settings.ENTRA_ADMIN_EMAILS and user.role != "admin"
    if mark_seen(user) | (is_new or user.email != email) | is_promoted:
        last_seen_at = user.last_seen_at

        def sign_in(stored):
            stored.last_seen_at, stored.email = last_seen_at, email
            if is_promoted:
                stored.role = "admin"

        return catalog.update_user(user_id, sign_in, create=lambda: user)
    return user


def load_user(request):
    if settings.AUTH_MODE == "swa":
        return swa_user(request) or Anonymous()
    user_id = request.session.get(SESSION_KEY)
    return (user_id and catalog.get_user(user_id)) or Anonymous()


class UserMiddleware:
    """Puts the signed-in user (session cookie, or the Static Web Apps header in `swa` mode) on every request."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        service = service_user(request)
        if service:
            request._dont_enforce_csrf_checks = True
        request.user = service or SimpleLazyObject(lambda: load_user(request))
        return self.get_response(request)


class UserAuthentication(SessionAuthentication):
    """Session login with CSRF tokens locally; behind Static Web Apps, which drops cookies, a custom header that cross-site forms cannot send."""

    def enforce_csrf(self, request):
        if settings.AUTH_MODE != "swa":
            return super().enforce_csrf(request)
        is_service = isinstance(request._request.user, ServiceUser)
        if request.method not in SAFE_METHODS and not is_service and request.headers.get(GUARD_HEADER) != GUARD_VALUE:
            raise PermissionDenied(f"Missing {GUARD_HEADER} header.")


def login(request, user):
    user.last_seen_at = ""
    if mark_seen(user):
        record_activity(user)
    request.session[SESSION_KEY] = user.id
    rotate_token(request)


def logout(request):
    request.session.flush()


def login_required(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        return view(request, *args, **kwargs) if request.user.is_authenticated else HttpResponseRedirect("/")
    return wrapped


def create_local_user(username, password, role="user"):
    user = User(id=f"{LOCAL_PREFIX}{uuid4().hex}", username=username, role=role, password_hash=make_password(password))
    catalog.save_user(user)
    return user


def authenticate(username, password):
    if not isinstance(username, str) or not isinstance(password, str):
        return None
    user = catalog.find_user(username)
    return user if user and user.password_hash and check_password(password, user.password_hash) else None

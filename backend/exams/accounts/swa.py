import base64
import binascii
import json

from exams.accounts.activity import mark_seen
from exams.accounts.admin_promotion import promotes_to_admin
from exams.store import users as user_store
from exams.store.records import User

SWA_PREFIX = "swa-"
PRINCIPAL_HEADER = "x-ms-client-principal"


def principal_of(request):
    """The signed-in person as Static Web Apps reports it; only trustworthy because the API is
    reachable through the Static Web App alone.
    """
    try:
        return json.loads(base64.b64decode(request.headers.get(PRINCIPAL_HEADER, ""), validate=True))
    except (binascii.Error, ValueError):
        return None


def swa_user(request):
    """The first sign-in registers the person as a user; admin addresses are promoted at sign-in, never demoted."""
    principal = principal_of(request)
    if (
        not isinstance(principal, dict)
        or principal.get("identityProvider") != "aad"
        or not principal.get("userId")
        or not principal.get("userDetails")
    ):
        return None
    user_id, email = f"{SWA_PREFIX}{principal['userId']}", principal["userDetails"].lower()
    user = user_store.get_user(user_id)
    is_new = user is None
    if is_new:
        user = User(id=user_id, username=email if user_store.find_user(email) is None else user_id)
    is_promoted = user.role != "admin" and promotes_to_admin(principal["userId"], email)
    if mark_seen(user) | (is_new or user.email != email) | is_promoted:
        last_seen_at = user.last_seen_at

        def sign_in(stored):
            stored.last_seen_at, stored.email = last_seen_at, email
            if is_promoted:
                stored.role = "admin"

        return user_store.update_user(user_id, sign_in, create=lambda: user)
    return user

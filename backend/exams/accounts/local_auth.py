from uuid import uuid4

from django.contrib.auth.hashers import check_password, make_password
from django.middleware.csrf import rotate_token

from exams.accounts.activity import mark_seen, record_activity
from exams.accounts.identity import SESSION_KEY
from exams.store import users as user_store
from exams.store.records import User

LOCAL_PREFIX = "local-"


def login(request, user):
    user.last_seen_at = ""
    if mark_seen(user):
        record_activity(user)
    request.session[SESSION_KEY] = user.id
    rotate_token(request)


def logout(request):
    request.session.flush()


def create_local_user(username, password, role="user"):
    user = User(id=f"{LOCAL_PREFIX}{uuid4().hex}", username=username, role=role, password_hash=make_password(password))
    user_store.save_user(user)
    return user


def authenticate(username, password):
    if not isinstance(username, str) or not isinstance(password, str):
        return None
    user = user_store.find_user(username)
    return user if user and user.password_hash and check_password(password, user.password_hash) else None

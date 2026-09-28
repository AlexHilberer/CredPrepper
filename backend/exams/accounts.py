from functools import wraps
from uuid import uuid4

from django.contrib.auth.hashers import check_password, make_password
from django.http import HttpResponseRedirect
from django.middleware.csrf import rotate_token
from django.utils.functional import SimpleLazyObject

from .store import catalog
from .store.records import User

SESSION_KEY = "user_id"
LOCAL_PREFIX = "local-"


class Anonymous:
    id = ""
    username = ""
    role = "user"
    is_admin = False
    is_authenticated = False
    is_active = False
    maintained_exams = ()


def load_user(request):
    user_id = request.session.get(SESSION_KEY)
    return (user_id and catalog.get_user(user_id)) or Anonymous()


class UserMiddleware:
    """Puts the signed-in user (from the session cookie) on every request."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.user = SimpleLazyObject(lambda: load_user(request))
        return self.get_response(request)


def login(request, user):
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
    user = catalog.find_user(username)
    return user if user and user.password_hash and check_password(password, user.password_hash) else None

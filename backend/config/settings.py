import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

DEBUG = os.environ.get("DEBUG", "1") == "1"
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key" if DEBUG else "")
if not SECRET_KEY:
    raise ImproperlyConfigured("DJANGO_SECRET_KEY is required when DEBUG is off")
ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1,backend").split(",")

INSTALLED_APPS = [
    "django.contrib.staticfiles",
    "rest_framework",
    "exams",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "exams.accounts.UserMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": ["django.template.context_processors.request"]
        },
    }
]

# No relational database: data lives in Azure Table and Blob Storage (Azurite locally), users in a table, sessions in signed cookies.
DATABASES = {}
SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"
STORAGE_CONNECTION_STRING = os.environ.get("STORAGE_CONNECTION_STRING", "")
STORAGE_ACCOUNT_NAME = os.environ.get("STORAGE_ACCOUNT_NAME", "")
STORAGE_PREFIX = os.environ.get("STORAGE_PREFIX", "")
if not (STORAGE_CONNECTION_STRING or STORAGE_ACCOUNT_NAME):
    raise ImproperlyConfigured("Set STORAGE_CONNECTION_STRING (Azurite or an account) or STORAGE_ACCOUNT_NAME (managed identity)")
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

STATIC_URL = "static/"
MEDIA_URL = "/api/media/"
UPLOAD_URL = "/api/uploads/"
DATA_DIR = os.environ.get("DATA_DIR", "/data")
STATICFILES_DIRS = []
LOGIN_URL = "/"

AUTH_MODE = os.environ.get("AUTH_MODE", "local")
if AUTH_MODE not in ("local", "entra", "both"):
    raise ImproperlyConfigured(f"AUTH_MODE must be 'local', 'entra' or 'both', not {AUTH_MODE!r}")
PUBLIC_URL = os.environ.get("PUBLIC_URL", "http://localhost:5173").rstrip("/")
CSRF_TRUSTED_ORIGINS = [PUBLIC_URL]
if not DEBUG:
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# The built frontend (production image only) and the token the PDF workers use to read data.
FRONTEND_DIST = Path(os.environ["FRONTEND_DIST"]) if os.environ.get("FRONTEND_DIST") else None
WHITENOISE_ROOT = FRONTEND_DIST
EXPORT_SERVICE_TOKEN = os.environ.get("EXPORT_SERVICE_TOKEN", "")
ENTRA_TENANT_ID = os.environ.get("ENTRA_TENANT_ID", "")
ENTRA_CLIENT_ID = os.environ.get("ENTRA_BACKEND_CLIENT_ID", "")
ENTRA_CLIENT_SECRET = os.environ.get("ENTRA_BACKEND_CLIENT_SECRET", "")
ENTRA_ADMIN_EMAILS = [email.strip().lower() for email in os.environ.get("ENTRA_ADMIN_EMAILS", "").split(",") if email.strip()]
if AUTH_MODE != "local" and not (ENTRA_TENANT_ID and ENTRA_CLIENT_ID and ENTRA_CLIENT_SECRET):
    raise ImproperlyConfigured("AUTH_MODE=entra or both needs ENTRA_TENANT_ID, ENTRA_BACKEND_CLIENT_ID and ENTRA_BACKEND_CLIENT_SECRET")

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "UNAUTHENTICATED_USER": "exams.accounts.Anonymous",
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
}

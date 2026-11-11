import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from .system_config import setting

BASE_DIR = Path(__file__).resolve().parent.parent

DEBUG = os.environ.get("DEBUG", "0") == "1"
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    raise ImproperlyConfigured("DJANGO_SECRET_KEY is required")
ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1,backend").split(",")

INSTALLED_APPS = [
    "rest_framework",
    "exams",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "exams.accounts.identity.UserMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": ["django.template.context_processors.request"]},
    }
]

# Data lives in Azure Table and Blob Storage (Azurite locally); with STORE_BACKEND=sql the catalog, questions, users and
# other relational data are in SQL Server instead (the rest stays on the storage account). Sessions are signed cookies.
STORE_BACKEND = os.environ.get("STORE_BACKEND", "table")
if STORE_BACKEND not in ("table", "sql"):
    raise ImproperlyConfigured(f"STORE_BACKEND must be 'table' or 'sql', not {STORE_BACKEND!r}")
DATABASES = {}
if STORE_BACKEND == "sql":
    SQL_AUTH = os.environ.get("SQL_AUTH", "password")
    if SQL_AUTH not in ("password", "msi"):
        raise ImproperlyConfigured(f"SQL_AUTH must be 'password' or 'msi', not {SQL_AUTH!r}")
    managed = SQL_AUTH == "msi"  # the identity of AZURE_CLIENT_ID signs in, no password
    DATABASES["default"] = {
        "ENGINE": "mssql",
        "NAME": os.environ.get("SQL_DATABASE", "certprepper"),
        "HOST": os.environ.get("SQL_HOST", "sqlserver"),
        "PORT": os.environ.get("SQL_PORT", "1433"),
        "USER": os.environ.get("AZURE_CLIENT_ID", "") if managed else os.environ.get("SQL_USER", ""),
        "PASSWORD": "" if managed else os.environ.get("SQL_PASSWORD", ""),
        "OPTIONS": {
            "python_driver": "mssql_python",
            "extra_params": os.environ.get(
                "SQL_EXTRA_PARAMS",
                "Authentication=ActiveDirectoryMSI;Encrypt=yes" if managed else "TrustServerCertificate=yes",
            ),
        },
    }
MIGRATION_MODULES = {"exams": "exams.store.migrations"}
SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"
STORAGE_CONNECTION_STRING = os.environ.get("STORAGE_CONNECTION_STRING", "")
STORAGE_ACCOUNT_NAME = os.environ.get("STORAGE_ACCOUNT_NAME", "")
STORAGE_PREFIX = os.environ.get("STORAGE_PREFIX", "")
BACKUP_STORAGE_ACCOUNT_NAME = os.environ.get(
    "BACKUP_STORAGE_ACCOUNT_NAME", ""
)  # another account for backups, reached with the managed identity
BACKUP_STORAGE_CONNECTION_STRING = os.environ.get("BACKUP_STORAGE_CONNECTION_STRING", "")
if not (STORAGE_CONNECTION_STRING or STORAGE_ACCOUNT_NAME):
    raise ImproperlyConfigured(
        "Set STORAGE_CONNECTION_STRING (Azurite or an account) or STORAGE_ACCOUNT_NAME (managed identity)"
    )
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

MEDIA_URL = "/api/media/"
UPLOAD_URL = "/api/uploads/"

AUTH_MODE = os.environ.get("AUTH_MODE", "local")
if AUTH_MODE not in ("local", "entra", "both", "swa"):
    raise ImproperlyConfigured(f"AUTH_MODE must be 'local', 'entra', 'both' or 'swa', not {AUTH_MODE!r}")
PUBLIC_URL = os.environ.get("PUBLIC_URL", "http://localhost:5173").rstrip("/")
CSRF_TRUSTED_ORIGINS = [PUBLIC_URL]
if not DEBUG:
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

EXPORT_SERVICE_TOKEN = os.environ.get("EXPORT_SERVICE_TOKEN", "")
MCP_PUBLIC_URL = os.environ.get("MCP_PUBLIC_URL", "").rstrip("/")
ENTRA_TENANT_ID = os.environ.get("ENTRA_TENANT_ID", "")
ENTRA_CLIENT_ID = os.environ.get("ENTRA_BACKEND_CLIENT_ID", "")
ENTRA_CLIENT_SECRET = os.environ.get("ENTRA_BACKEND_CLIENT_SECRET", "")
ENTRA_ADMIN_EMAILS = [
    email.strip().lower() for email in os.environ.get("ENTRA_ADMIN_EMAILS", "").split(",") if email.strip()
]
if AUTH_MODE in ("entra", "both") and not (ENTRA_TENANT_ID and ENTRA_CLIENT_ID and ENTRA_CLIENT_SECRET):
    raise ImproperlyConfigured(
        "AUTH_MODE=entra or both needs ENTRA_TENANT_ID, ENTRA_BACKEND_CLIENT_ID and ENTRA_BACKEND_CLIENT_SECRET"
    )

REST_FRAMEWORK = {
    "EXCEPTION_HANDLER": "exams.core.exceptions.handle_exception",
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_AUTHENTICATION_CLASSES": ["exams.accounts.identity.UserAuthentication"],
    "UNAUTHENTICATED_USER": "exams.accounts.identity.Anonymous",
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
}


def model_env(name, default=""):
    """MODEL_<name> wins: a Foundry hosted agent may not set FOUNDRY_* variables itself."""
    return os.environ.get(f"MODEL_{name}", os.environ.get(f"FOUNDRY_{name}", default))


FOUNDRY_ENDPOINT = model_env("ENDPOINT")
FOUNDRY_API_KEY = os.environ.get("FOUNDRY_API_KEY", "")
FOUNDRY_AUTH = model_env("AUTH", "key")  # "entra" signs the model calls with the running identity
AZURE_CLIENT_ID = os.environ.get("AZURE_CLIENT_ID", "")
IMPORT_AGENT_URL = os.environ.get("IMPORT_AGENT_URL", "")  # the queue trigger posts import messages here
FOUNDRY_EMBEDDINGS_DEPLOYMENT = model_env("EMBEDDINGS_DEPLOYMENT")
FOUNDRY_PDF_DEPLOYMENT = model_env("PDF_DEPLOYMENT", "pdf")
FOUNDRY_ASSISTANT_DEPLOYMENT = model_env("ASSISTANT_DEPLOYMENT", "assistant")
FOUNDRY_CHAT_TOKENS_PER_MINUTE = int(
    os.environ.get("FOUNDRY_CHAT_TOKENS_PER_MINUTE", setting("llm", "chat_tokens_per_minute"))
)
SIMILARITY_THRESHOLD = float(os.environ.get("SIMILARITY_THRESHOLD", setting("similarity", "threshold")))
SIMILARITY_STRONG = float(os.environ.get("SIMILARITY_STRONG", setting("similarity", "strong_threshold")))

# Pieces of a large upload arrive as raw request bodies of up to 8 MB.
DATA_UPLOAD_MAX_MEMORY_SIZE = 9 * 1024 * 1024

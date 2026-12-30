import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_env(path):
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition("=")
            if sep and not key.startswith("#"):
                os.environ.setdefault(key.strip(), value.strip())


_load_env(BASE_DIR / ".env")


def _flag(name):
    return os.environ.get(name, "0") == "1"


def _list(name):
    return [v.strip() for v in os.environ.get(name, "").split(",") if v.strip()]


SECRET_KEY = os.environ["SECRET_KEY"]
DEBUG = _flag("DEBUG")
ALLOWED_HOSTS = _list("ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = _list("CSRF_TRUSTED_ORIGINS")
TRUST_PROXY = _flag("TRUST_PROXY")
SUPERADMIN_EMAIL = os.environ.get("SUPERADMIN_EMAIL", "")
SUPERADMIN_PASSWORD = os.environ.get("SUPERADMIN_PASSWORD", "")

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.humanize",
    "whitenoise.runserver_nostatic",
    "django.contrib.staticfiles",
    "config",
    "accounts",
    "schools",
    "library",
    "learning",
    "billing",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "config.middleware.RefuseNulMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "billing.middleware.PlanMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "accounts.nav.navigation",
            ],
            "builtins": ["accounts.templatetags.shelf"],
        },
    }
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("DB_NAME", "sabakshelf"),
        "USER": os.environ.get("DB_USER", "sabakshelf"),
        "PASSWORD": os.environ.get("DB_PASSWORD", ""),
        "HOST": os.environ.get("DB_HOST", "127.0.0.1"),
        "PORT": os.environ.get("DB_PORT", "5433"),
        "CONN_MAX_AGE": 60,
        "ATOMIC_REQUESTS": True,
    }
}

AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "accounts.hashers.PinHasher",
]
LOGIN_URL = "/login/"
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14

LANGUAGE_CODE = "en-gb"
TIME_ZONE = "Asia/Karachi"
USE_I18N = False
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
if not DEBUG:
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
    }

# Uploads are never given a public URL: every file goes through a permission check.
PRIVATE_MEDIA_ROOT = os.environ.get("PRIVATE_MEDIA_ROOT") or str(BASE_DIR / "private_media")
PDF_MAX_BYTES = 50 * 1024 * 1024
IMAGE_MAX_BYTES = 5 * 1024 * 1024
DATA_UPLOAD_MAX_NUMBER_FIELDS = 10_000  # "Tick all" in a big school sends one field for each student

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
X_FRAME_OPTIONS = "DENY"
# YouTube refuses to play embeds when the page sends no referrer.
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https") if TRUST_PROXY else None
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30

# HSTS stays on this host only: other subdomains may belong to other sites.
SILENCED_SYSTEM_CHECKS = ["security.W005", "security.W021"]

# ---------- CodeAIBC Studio (studio.codeaibc.commandercity.org/<user>/<project>/) ----------
# Its generated codeaibc_settings.py imports this file, then sets the database, hosts and proxy header.
# The app runs read-only, under a sub-folder, inside a browser sandbox. See DEPLOY.md.
PRIVATE_FILES_IN_DATABASE = False
CODEAIBC = bool(os.environ.get("SCRIPT_NAME")) and "DATABASE_URL" in os.environ
if CODEAIBC:
    FORCE_SCRIPT_NAME = os.environ["SCRIPT_NAME"].rstrip("/")
    STATIC_URL = FORCE_SCRIPT_NAME + "/static/"
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},  # no collectstatic there
    }
    PRIVATE_FILES_IN_DATABASE = True  # nothing written to the container's disk survives
    PDF_MAX_BYTES = 25 * 1024 * 1024  # the studio accepts uploads up to 30 MB
    SESSION_COOKIE_NAME, CSRF_COOKIE_NAME = "sabak_session", "sabak_csrf"  # other apps share the domain
    SECURE_HSTS_SECONDS = 0  # not our domain to set
    MIDDLEWARE = [m.replace("django.middleware.csrf.CsrfViewMiddleware", "config.middleware.SandboxCsrfMiddleware") for m in MIDDLEWARE]
    MIDDLEWARE.append("config.middleware.PrefixLinksMiddleware")

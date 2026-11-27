"""
Settings for the Starlink ISP Platform backend.

Every secret comes from environment variables (see .env.example).
Never commit real keys, router passwords or payment credentials.
"""
import os
from datetime import timedelta
from pathlib import Path

try:
    from celery.schedules import crontab
except ImportError:  # pragma: no cover
    def crontab(**kw):
        return timedelta(days=1)

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name, default=None, cast=str):
    value = os.environ.get(name, default)
    if value is None:
        return None
    if cast is bool:
        return str(value).lower() in ("1", "true", "yes", "on")
    if cast is list:
        return [v.strip() for v in str(value).split(",") if v.strip()]
    return cast(value)


DEBUG = env("DJANGO_DEBUG", "false", bool)
SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-me" if DEBUG else None)
if not SECRET_KEY:
    raise RuntimeError("DJANGO_SECRET_KEY must be set in production")

ALLOWED_HOSTS = env("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1", list)
CSRF_TRUSTED_ORIGINS = env("DJANGO_CSRF_TRUSTED_ORIGINS", "", list)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework.authtoken",
    "apps.accounts",
    "apps.audit",
    "apps.customers",
    "apps.plans",
    "apps.network",
    "apps.billing",
    "apps.notifications",
    "apps.hotspot",
    "apps.payments",
    "apps.support",
    "apps.operations",
    "apps.agents",
    "apps.assistant",
    "apps.channels",
    "apps.staff",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "apps.audit.middleware.SecurityHeadersMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

# --- Database: PostgreSQL in production, SQLite for local development/tests ---
if env("DATABASE_NAME"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("DATABASE_NAME"),
            "USER": env("DATABASE_USER"),
            "PASSWORD": env("DATABASE_PASSWORD"),
            "HOST": env("DATABASE_HOST", "localhost"),
            "PORT": env("DATABASE_PORT", "5432"),
            "CONN_MAX_AGE": 60,
        }
    }
else:
    DATABASES = {
        "default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}
    }

AUTH_USER_MODEL = "accounts.User"

# Argon2 first: the strongest password hashing Django supports.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en"
LANGUAGES = [("en", "English"), ("sw", "Kiswahili")]
TIME_ZONE = "Africa/Nairobi"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# Uploaded complaint photos are private: served only through authenticated views.
MEDIA_ROOT = Path(env("PRIVATE_MEDIA_ROOT", str(BASE_DIR / "private_media")))
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Security hardening ---
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
if not DEBUG:
    SECURE_SSL_REDIRECT = env("DJANGO_SSL_REDIRECT", "true", bool)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.TokenAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "60/min",
        "user": "240/min",
        "login": "10/min",
        "voucher": "10/min",
        "payment": "6/min",
        "assistant": "20/min",
    },
}

CACHES = {
    "default": (
        {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": env("REDIS_URL")}
        if env("REDIS_URL")
        else {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
    )
}

# --- Celery (scheduled jobs: reminders, expiry, reconciliation) ---
CELERY_BROKER_URL = env("REDIS_URL", "redis://localhost:6379/0")
# Without a Redis/worker (e.g. a quick preview), run background jobs inline instead of failing.
CELERY_TASK_ALWAYS_EAGER = env("CELERY_EAGER", "false", bool)
CELERY_TIMEZONE = TIME_ZONE
CELERY_BEAT_SCHEDULE = {
    "customer-links": {"task": "apps.network.tasks.check_customer_links", "schedule": timedelta(minutes=3)},
    "equipment-instalments": {"task": "apps.billing.tasks.collect_instalments", "schedule": timedelta(hours=6)},
    "expire-subscriptions": {"task": "apps.billing.tasks.expire_subscriptions", "schedule": timedelta(minutes=5)},
    "billing-reminders": {"task": "apps.notifications.tasks.send_billing_reminders", "schedule": timedelta(minutes=30)},
    "expire-vouchers": {"task": "apps.hotspot.tasks.expire_vouchers", "schedule": timedelta(minutes=5)},
    "start-pauses": {"task": "apps.billing.tasks.start_due_pauses", "schedule": timedelta(minutes=15)},
    "voucher-usage": {"task": "apps.hotspot.tasks.update_voucher_usage", "schedule": timedelta(minutes=5)},
    "resume-pauses": {"task": "apps.billing.tasks.resume_due_pauses", "schedule": timedelta(minutes=15)},
    "offpeak-start": {"task": "apps.billing.tasks.offpeak_boost_start", "schedule": crontab(hour=1, minute=0)},
    "offpeak-end": {"task": "apps.billing.tasks.offpeak_boost_end", "schedule": crontab(hour=6, minute=0)},
    "detect-offline-sites": {"task": "apps.network.tasks.detect_offline_sites", "schedule": timedelta(minutes=1)},
    "live-sessions": {"task": "apps.network.tasks.import_live_sessions", "schedule": timedelta(minutes=1)},
    "import-usage": {"task": "apps.network.tasks.import_usage", "schedule": timedelta(hours=1)},
    "reconcile-stk": {"task": "apps.payments.tasks.reconcile_pending_stk", "schedule": timedelta(minutes=5)},
}
if env("DEMO_DATA", "0") == "1":
    CELERY_BEAT_SCHEDULE["demo-tick"] = {"task": "apps.network.tasks.demo_tick", "schedule": timedelta(minutes=1)}


# FreeRADIUS database (milestone 2): set RADIUS_DB_NAME to enable FreeRadiusSQLBackend and usage import.
if env("RADIUS_DB_NAME"):
    DATABASES["radius"] = {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("RADIUS_DB_NAME"),
        "USER": env("RADIUS_DB_USER", "radius"),
        "PASSWORD": env("RADIUS_DB_PASSWORD"),
        "HOST": env("RADIUS_DB_HOST", "localhost"),
        "PORT": env("RADIUS_DB_PORT", "5432"),
    }
RADIUS_NAS = {"host": env("RADIUS_NAS_HOST", "10.255.0.1"), "coa_port": env("RADIUS_NAS_COA_PORT", "3799", int),
              "secret": env("RADIUS_NAS_SECRET", "")}

# Frontend calls the API through the same domain (Next.js rewrites), so CORS is not needed.

# --- Business settings ---
ISP = {
    "BRAND_NAME": env("ISP_BRAND_NAME", "Zynet"),
    "ACCOUNT_PREFIX": env("ISP_ACCOUNT_PREFIX", "ZN"),
    "GRACE_HOURS": env("ISP_GRACE_HOURS", "6", int),
    "REMINDER_DAYS_BEFORE": env("ISP_REMINDER_DAYS_BEFORE", "2", int),
    "QUIET_HOURS": (21, 7),
    "PAYBILL_NUMBER": env("MPESA_SHORTCODE", "174379"),
    "HOTSPOT_ACCOUNT": "HOTSPOT",
    "MAX_TICKET_PHOTOS": 5,
    "MAX_PHOTO_BYTES": 8 * 1024 * 1024,
}

MPESA = {
    "ENV": env("MPESA_ENV", "sandbox"),
    "CONSUMER_KEY": env("MPESA_CONSUMER_KEY", ""),
    "CONSUMER_SECRET": env("MPESA_CONSUMER_SECRET", ""),
    "SHORTCODE": env("MPESA_SHORTCODE", "174379"),
    "PASSKEY": env("MPESA_PASSKEY", ""),
    "CALLBACK_BASE_URL": env("MPESA_CALLBACK_BASE_URL", "https://api.zynet.co.ke"),
    # Secret path segment so random people cannot post fake callbacks.
    "CALLBACK_TOKEN": env("MPESA_CALLBACK_TOKEN", "change-me-callback-token"),
    # Safaricom's published callback IPs; leave empty to skip the IP check in development.
    "ALLOWED_IPS": env("MPESA_ALLOWED_IPS", "", list),
}
import sys as _sys

if "test" in _sys.argv:  # tests mock Daraja itself; give them keys so "not configured" doesn't short-circuit
    MPESA.update({k: MPESA.get(k) or "test" for k in ("CONSUMER_KEY", "CONSUMER_SECRET", "PASSKEY")})

BANK_WEBHOOK_SECRET = env("BANK_WEBHOOK_SECRET", "change-me-bank-secret")
CARD_WEBHOOK_SECRET = env("CARD_WEBHOOK_SECRET", "change-me-card-secret")

SMS_BACKEND = env("SMS_BACKEND", "apps.notifications.backends.ConsoleBackend")

# Email (password reset codes, receipts). Console in development; SMTP (e.g. Zoho, Google Workspace) in production.
EMAIL_BACKEND = env("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", "")
EMAIL_PORT = env("EMAIL_PORT", "587", int)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env("EMAIL_USE_TLS", "true", bool)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "Zynet <no-reply@zynet.co.ke>")
RADIUS_BACKEND = env("RADIUS_BACKEND", "apps.network.radius.LoggingRadiusBackend")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO")},
}

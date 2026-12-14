"""Production settings for FestCity (ПР14).

Настройки читаются из переменных окружения, чтобы в репозитории не было
паролей и ключей. Файл подключается через ``DJANGO_SETTINGS_MODULE``
(см. ``deploy/festcity.env.example`` и ``deploy/festcity.service``).
"""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from .settings import *  # noqa: F401,F403


def env_bool(name, default=False):
    """Прочитать логическое значение из переменной окружения."""
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_list(name, default=""):
    """Прочитать список значений, разделённых запятой."""
    value = os.environ.get(name, default)
    return [item.strip() for item in value.split(",") if item.strip()]


# --- Основные параметры -------------------------------------------------
DEBUG = env_bool("DJANGO_DEBUG", False)

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY or SECRET_KEY.startswith("django-insecure"):
    raise ImproperlyConfigured(
        "Задайте DJANGO_SECRET_KEY: длинную случайную строку без "
        "префикса django-insecure."
    )

ALLOWED_HOSTS = env_list(
    "DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1"
)
CSRF_TRUSTED_ORIGINS = env_list(
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    "https://localhost,https://127.0.0.1",
)

APP_VERSION = os.environ.get("APP_VERSION", "14.0")

# Debug Toolbar и его middleware в production не подключаются.
INSTALLED_APPS = [
    app for app in INSTALLED_APPS if app != "debug_toolbar"
]
MIDDLEWARE = [
    middleware
    for middleware in MIDDLEWARE
    if not middleware.startswith("debug_toolbar.")
]

# --- База данных --------------------------------------------------------
POSTGRES_DB = os.environ.get("POSTGRES_DB", "")
if POSTGRES_DB:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": POSTGRES_DB,
            "USER": os.environ.get("POSTGRES_USER", "festcity"),
            "PASSWORD": os.environ.get("POSTGRES_PASSWORD", ""),
            "HOST": os.environ.get("POSTGRES_HOST", "127.0.0.1"),
            "PORT": os.environ.get("POSTGRES_PORT", "5432"),
            "CONN_MAX_AGE": int(os.environ.get("DB_CONN_MAX_AGE", "60")),
            "CONN_HEALTH_CHECKS": True,
            "OPTIONS": {"connect_timeout": 5},
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": Path(
                os.environ.get("DJANGO_SQLITE_PATH", BASE_DIR / "db.sqlite3")
            ),
        }
    }

# --- Статика и медиа ----------------------------------------------------
STATIC_ROOT = Path(
    os.environ.get("DJANGO_STATIC_ROOT", BASE_DIR / "staticfiles")
)
MEDIA_ROOT = Path(
    os.environ.get("DJANGO_MEDIA_ROOT", "/var/lib/festcity/media")
)

# ManifestStaticFilesStorage добавляет хеш к имени файла: Nginx может
# кэшировать статику на год, а после деплоя ссылки меняются автоматически.
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": (
            "django.contrib.staticfiles.storage."
            "ManifestStaticFilesStorage"
        ),
    },
}

# --- Безопасность -------------------------------------------------------
# Nginx завершает TLS и передаёт исходную схему в этом заголовке.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", True)
SESSION_COOKIE_SECURE = env_bool("DJANGO_SECURE_COOKIES", True)
CSRF_COOKIE_SECURE = env_bool("DJANGO_SECURE_COOKIES", True)
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

HSTS_SECONDS = int(
    os.environ.get(
        "DJANGO_HSTS_SECONDS",
        "31536000" if SECURE_SSL_REDIRECT else "0",
    )
)
SECURE_HSTS_SECONDS = HSTS_SECONDS
SECURE_HSTS_INCLUDE_SUBDOMAINS = HSTS_SECONDS > 0
SECURE_HSTS_PRELOAD = HSTS_SECONDS > 0

# --- Логирование --------------------------------------------------------
LOG_DIR = Path(os.environ.get("DJANGO_LOG_DIR", "/var/log/festcity"))
LOG_FILE = Path(os.environ.get("DJANGO_LOG_FILE", LOG_DIR / "django.log"))

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": (
                "{asctime} {levelname} {name} "
                "[pid:{process:d}] {message}"
            ),
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": os.environ.get("DJANGO_LOG_LEVEL", "INFO"),
    },
    "loggers": {
        "django.request": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
        "django.security": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
    },
}

# Файловый журнал включается на сервере (DJANGO_LOG_TO_FILE=1).
# В контейнерах и при локальной проверке достаточно stdout/journald.
if env_bool("DJANGO_LOG_TO_FILE", False):
    LOGGING["handlers"]["file"] = {
        "class": "logging.handlers.RotatingFileHandler",
        "filename": str(LOG_FILE),
        "maxBytes": 10 * 1024 * 1024,
        "backupCount": 5,
        "encoding": "utf-8",
        "formatter": "verbose",
    }
    LOGGING["root"]["handlers"].append("file")
    for logger in LOGGING["loggers"].values():
        logger["handlers"].append("file")

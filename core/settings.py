"""Django settings for the Videoflix backend (values come from the .env file)."""

import os
import sys
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent


def env_list(name, default):
    """Return a comma separated environment variable as a list."""
    return [item.strip() for item in os.environ.get(name, default).split(',') if item.strip()]


def env_bool(name, default):
    """Return an environment variable as a boolean ('True'/'False')."""
    return os.environ.get(name, str(default)).lower() == 'true'


SECRET_KEY = os.getenv('SECRET_KEY', default='django-insecure-@#x5h3zj!g+8g1v@2^b6^9$8&f1r7g$@t3v!p4#=g0r5qzj4m3')

DEBUG = env_bool('DEBUG', True)

ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS", default="localhost").split(",")
CSRF_TRUSTED_ORIGINS = os.environ.get("CSRF_TRUSTED_ORIGINS", default="http://localhost:4200").split(",")

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'rest_framework_simplejwt.token_blacklist',
    'corsheaders',
    'django_rq',
    'import_export',
    'auth_app',
    'video_app',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

# Django Debug Toolbar: only for local development (DEBUG=True), never in
# tests (recommended by the toolbar docs). Requests reach Django through
# nginx, so the IP check (INTERNAL_IPS) cannot work: show it whenever DEBUG.
TESTING = 'test' in sys.argv
ENABLE_DEBUG_TOOLBAR = DEBUG and not TESTING
INSTALLED_APPS += ['debug_toolbar'] if ENABLE_DEBUG_TOOLBAR else []
MIDDLEWARE += ['debug_toolbar.middleware.DebugToolbarMiddleware'] if ENABLE_DEBUG_TOOLBAR else []
DEBUG_TOOLBAR_CONFIG = {'SHOW_TOOLBAR_CALLBACK': lambda request: DEBUG}

ROOT_URLCONF = 'core.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'core.wsgi.application'

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("DB_NAME", default="videoflix_db"),
        "USER": os.environ.get("DB_USER", default="videoflix_user"),
        "PASSWORD": os.environ.get("DB_PASSWORD", default="supersecretpassword"),
        "HOST": os.environ.get("DB_HOST", default="db"),
        "PORT": os.environ.get("DB_PORT", default=5432)
    }
}

CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": os.environ.get("REDIS_LOCATION", default="redis://redis:6379/1"),
        "OPTIONS": {
            "CLIENT_CLASS": "django_redis.client.DefaultClient"
        },
        "KEY_PREFIX": "videoflix"
    }
}

RQ_QUEUES = {
    'default': {
        'HOST': os.environ.get("REDIS_HOST", default="redis"),
        'PORT': os.environ.get("REDIS_PORT", default=6379),
        'DB': os.environ.get("REDIS_DB", default=0),
        'DEFAULT_TIMEOUT': 900,
        'REDIS_CLIENT_KWARGS': {},
    },
}

VALIDATOR_PREFIX = 'django.contrib.auth.password_validation.'
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': VALIDATOR_PREFIX + 'UserAttributeSimilarityValidator'},
    {'NAME': VALIDATOR_PREFIX + 'MinimumLengthValidator'},
    {'NAME': VALIDATOR_PREFIX + 'CommonPasswordValidator'},
    {'NAME': VALIDATOR_PREFIX + 'NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# Django >= 5.1 replaced STATICFILES_STORAGE with the STORAGES setting.
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'auth_app.api.authentication.CookieJWTAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
}

# The frontend refreshes the access token every 20 minutes.
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=30),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=1),
}

# Auth cookies. Locally (http) they are not "Secure" and use SameSite "Lax".
# On the server (frontend and API on different domains) the two .env
# values must be "True" (secure) and "None" (samesite).
JWT_COOKIE_SECURE = env_bool('JWT_COOKIE_SECURE', False)
JWT_COOKIE_SAMESITE = os.environ.get('JWT_COOKIE_SAMESITE', 'Lax')

CORS_ALLOWED_ORIGINS = env_list('CORS_ALLOWED_ORIGINS', 'http://127.0.0.1:5500,http://localhost:5500')
CORS_ALLOW_CREDENTIALS = True

# Behind Cloudflare the request reaches nginx over http, and the nginx.conf of the
# Docker setup always sends X-Forwarded-Proto "http". Cloudflare adds the header
# Cf-Visitor with the original scheme, so Django builds https links from it.
SECURE_PROXY_SSL_HEADER = ('HTTP_CF_VISITOR', '{"scheme":"https"}')

# Django 6.1 configures email with MAILERS (EMAIL_* settings are deprecated).
# The .env variable names from the Developer Akademie template stay the same.
SMTP_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_BACKEND_PATH = os.environ.get('EMAIL_BACKEND', SMTP_BACKEND)
SMTP_OPTIONS = {
    'host': os.environ.get('EMAIL_HOST', 'localhost'),
    'port': int(os.environ.get('EMAIL_PORT', 587)),
    'username': os.environ.get('EMAIL_HOST_USER', ''),
    'password': os.environ.get('EMAIL_HOST_PASSWORD', ''),
    'use_tls': env_bool('EMAIL_USE_TLS', True),
    'use_ssl': env_bool('EMAIL_USE_SSL', False),
    'timeout': 30,
}
MAILERS = {
    'default': {
        'BACKEND': EMAIL_BACKEND_PATH,
        'OPTIONS': SMTP_OPTIONS if EMAIL_BACKEND_PATH == SMTP_BACKEND else {},
    },
}
DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', 'noreply@videoflix.local')

# Password reset links are valid for 24 hours (as written in the email).
PASSWORD_RESET_TIMEOUT = 60 * 60 * 24

# Links in activation / password reset emails point to the frontend.
FRONTEND_URL = os.environ.get('FRONTEND_URL', 'http://127.0.0.1:5500').rstrip('/')

"""Legal Link Attorneys API: Django settings.

Every secret and deployment-specific value comes from the environment (see .env.example).
Nothing sensitive is committed. The application refuses to start with a weak or missing JWT secret.
"""
import os
import sys
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name, default=None, required=False):
    v = os.environ.get(name, default)
    if required and not v:
        raise ImproperlyConfigured(f'Environment variable {name} is required.')
    return v


def env_bool(name, default=False):
    return str(os.environ.get(name, str(default))).strip().lower() in ('1', 'true', 'yes', 'on')


def env_list(name, default=''):
    return [x.strip() for x in os.environ.get(name, default).split(',') if x.strip()]


TESTING = 'test' in sys.argv
DEBUG = env_bool('DJANGO_DEBUG', False)

SECRET_KEY = env('DJANGO_SECRET_KEY', 'test-only-django-secret-key-not-for-production-use-0123456789' if TESTING else None, required=True)
if not TESTING and len(SECRET_KEY) < 40:
    raise ImproperlyConfigured('DJANGO_SECRET_KEY must be at least 40 characters.')

JWT_SECRET = env('LLA_JWT_SECRET', 'test-only-jwt-secret-key-0123456789-abcdefghij' if TESTING else None, required=True)
if len(JWT_SECRET) < 32:
    raise ImproperlyConfigured('LLA_JWT_SECRET must be at least 32 characters.')
JWT_IDLE_MINUTES = int(env('LLA_SESSION_IDLE_MINUTES', 30))
JWT_ABSOLUTE_HOURS = int(env('LLA_SESSION_ABSOLUTE_HOURS', 8))
SESSION_COOKIE_NAME_LLA = 'lla_session'
COOKIE_SECURE = env_bool('LLA_COOKIE_SECURE', True)

ALLOWED_HOSTS = env_list('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1' if (DEBUG or TESTING) else '')
if not ALLOWED_HOSTS and not DEBUG:
    raise ImproperlyConfigured('DJANGO_ALLOWED_HOSTS must be set (comma separated host names).')

INSTALLED_APPS = [
    'django.contrib.contenttypes',
    'django.contrib.auth',
    'corsheaders',
    'rest_framework',
    'common',
    'accounts',
    'crm',
    'matters',
    'documents',
    'work',
    'billing',
    'portal',
    'directory',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'common.security.CsrfHeaderMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'common.security.SecurityHeadersMiddleware',
    'common.security.SessionRefreshMiddleware',
]

ROOT_URLCONF = 'config.urls'
WSGI_APPLICATION = 'config.wsgi.application'
AUTH_USER_MODEL = 'accounts.User'
LANGUAGE_CODE = 'en-gb'
TIME_ZONE = 'Africa/Dar_es_Salaam'
USE_TZ = True
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': env('LLA_DB_NAME', 'defaultdb'),
        'USER': env('LLA_DB_USER', 'postgres'),
        'PASSWORD': env('LLA_DB_PASSWORD', ''),
        'HOST': env('LLA_DB_HOST', 'localhost'),
        'PORT': env('LLA_DB_PORT', '5432'),
        'CONN_MAX_AGE': 60,
        'CONN_HEALTH_CHECKS': True,
        'OPTIONS': {'sslmode': env('LLA_DB_SSLMODE', 'prefer')},
    }
}

CACHES = {  # used for login lockout and rate limits; shared by every worker
    'default': {'BACKEND': 'django.core.cache.backends.db.DatabaseCache', 'LOCATION': 'lla_cache'},
}

PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.Argon2PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2PasswordHasher',
]
if TESTING:
    PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': ['common.auth.CookieJWTAuthentication'],
    'DEFAULT_PERMISSION_CLASSES': ['common.permissions.ActionPermission'],
    'DEFAULT_RENDERER_CLASSES': ['rest_framework.renderers.JSONRenderer'],
    'DEFAULT_PARSER_CLASSES': ['rest_framework.parsers.JSONParser'],
    'EXCEPTION_HANDLER': 'common.errors.exception_handler',
    'UNAUTHENTICATED_USER': None,
    'DEFAULT_THROTTLE_CLASSES': [],
    'DEFAULT_THROTTLE_RATES': {'service_request': '5/hour', 'public_read': '240/min'},
    'DEFAULT_PAGINATION_CLASS': None,
    'URL_FORMAT_OVERRIDE': None,
}

# Cross-origin access is denied unless an origin is explicitly listed.
CORS_ALLOWED_ORIGINS = env_list('LLA_CORS_ORIGINS', '')
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_METHODS = ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS']
CORS_ALLOW_HEADERS = ['content-type', 'x-requested-with']

# Request size limits (JSON bodies are small; uploads are checked against the configurable limit in the view).
DATA_UPLOAD_MAX_MEMORY_SIZE = 1 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
HARD_UPLOAD_LIMIT_MB = 26
DATA_UPLOAD_MAX_NUMBER_FIELDS = 200

# Transport security (behind TLS in production)
SECURE_SSL_REDIRECT = env_bool('LLA_FORCE_HTTPS', False)
SECURE_HSTS_SECONDS = 31536000 if not DEBUG else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'no-referrer'
SECURE_CROSS_ORIGIN_OPENER_POLICY = 'same-origin'
X_FRAME_OPTIONS = 'DENY'
if env_bool('LLA_BEHIND_PROXY', False):
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
TRUST_PROXY_IP = env_bool('LLA_BEHIND_PROXY', False)  # read the client IP from X-Forwarded-For (first hop) only behind our own proxy

# Documents
STORAGE_DIR = Path(env('LLA_STORAGE_DIR', str(BASE_DIR / 'storage')))

# Firm details printed on generated documents
FIRM_NAME = env('LLA_FIRM_NAME', 'Legal Link Attorneys Limited')
FIRM_ADDRESS = env('LLA_FIRM_ADDRESS', 'Ufukoni Road, Sea View Street, Kivukoni, Dar es Salaam, Tanzania; P.O. Box 14277')
FIRM_PHONE = env('LLA_FIRM_PHONE', '')

# Mail: service requests are e-mailed to the firm's professional address.
FIRM_EMAIL = env('LLA_FIRM_EMAIL', 'legallinkattorneys@gmail.com')
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend' if env('LLA_SMTP_HOST') else 'django.core.mail.backends.console.EmailBackend'
EMAIL_HOST = env('LLA_SMTP_HOST', '')
EMAIL_PORT = int(env('LLA_SMTP_PORT', 587))
EMAIL_HOST_USER = env('LLA_SMTP_USER', '')
EMAIL_HOST_PASSWORD = env('LLA_SMTP_PASSWORD', '')
EMAIL_USE_TLS = env_bool('LLA_SMTP_TLS', True)
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = env('LLA_MAIL_FROM', EMAIL_HOST_USER or 'no-reply@legallink.local')

# First superuser (created once by `manage.py bootstrap_admin` or at start-up if the table is empty)
BOOTSTRAP_ADMIN_EMAIL = env('LLA_BOOTSTRAP_ADMIN_EMAIL', '')
BOOTSTRAP_ADMIN_NAME = env('LLA_BOOTSTRAP_ADMIN_NAME', 'System Administrator')
BOOTSTRAP_ADMIN_PASSWORD = env('LLA_BOOTSTRAP_ADMIN_PASSWORD', '')

LOGGING = {
    'version': 1, 'disable_existing_loggers': False,
    'handlers': {'console': {'class': 'logging.StreamHandler'}},
    'root': {'handlers': ['console'], 'level': env('LLA_LOG_LEVEL', 'INFO')},
}

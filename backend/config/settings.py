"""
Django settings for UwanjaOS (config project).
"""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Load variables from backend/.env
load_dotenv(BASE_DIR / '.env')


def env_list(name):
    """A comma-separated environment variable as a list (empty if unset)."""
    return [item.strip() for item in os.getenv(name, '').split(',') if item.strip()]


# Core settings

DEV_SECRET_KEY = 'django-insecure-dev-only-key-change-me'
SECRET_KEY = os.getenv('SECRET_KEY', DEV_SECRET_KEY)

# On a real server set DEBUG=False. Anything but the word True counts as off.
DEBUG = os.getenv('DEBUG', 'True') == 'True'

if not DEBUG and SECRET_KEY == DEV_SECRET_KEY:
    raise ImproperlyConfigured(
        'Set a long random SECRET_KEY in the environment when DEBUG is False.'
    )

# The host may tell the app its public address in RAILWAY_PUBLIC_DOMAIN (Railway).
# Anywhere else, set ALLOWED_HOSTS, FRONTEND_URL and CSRF_TRUSTED_ORIGINS yourself.
PUBLIC_DOMAIN = os.getenv('RAILWAY_PUBLIC_DOMAIN', '')

# localhost for development, plus ngrok so Safaricom can reach the M-Pesa callback.
# The leading dot allows any ngrok-free.dev address, so a new tunnel needs no edit.
# On a server, ALLOWED_HOSTS (comma-separated) adds your domain names.
ALLOWED_HOSTS = [
    'localhost',
    '127.0.0.1',
    '.ngrok-free.dev',
    *([PUBLIC_DOMAIN] if PUBLIC_DOMAIN else []),
    *env_list('ALLOWED_HOSTS'),
]


# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Third party
    'rest_framework',
    'corsheaders',
    'allauth',
    'allauth.account',
    'allauth.headless',

    'core',
    'organisations',
    'accounts',
    'federation',
    'clubs',
    'matches',
    'payments',
    'officials',
    'content',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',  # must be first
    'django.middleware.security.SecurityMiddleware',
    # Serves the built website and admin styling on a server (not needed in development).
    *([] if DEBUG else ['whitenoise.middleware.WhiteNoiseMiddleware']),
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'allauth.account.middleware.AccountMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'core' / 'templates'],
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

WSGI_APPLICATION = 'config.wsgi.application'

AUTH_USER_MODEL = 'accounts.User'

# Database
# On a server, DATABASE_URL (Railway's Postgres provides it) wins.
# Otherwise SQLite, or PostgreSQL when USE_POSTGRES=True is set in .env.

if os.getenv('DATABASE_URL'):
    import dj_database_url

    DATABASES = {
        'default': dj_database_url.parse(
            os.environ['DATABASE_URL'], conn_max_age=600, conn_health_checks=True
        )
    }
elif os.getenv('USE_POSTGRES') == 'True':
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.getenv('DB_NAME'),
            'USER': os.getenv('DB_USER'),
            'PASSWORD': os.getenv('DB_PASSWORD'),
            'HOST': os.getenv('DB_HOST', 'localhost'),
            'PORT': os.getenv('DB_PORT', '5432'),
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }


# Password validation

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {'min_length': 10},
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization

LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'Africa/Nairobi'

USE_I18N = True

USE_TZ = True


# Static files

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'  # where collectstatic gathers the admin's files

# The built React site (the Dockerfile puts it here). When the folder exists,
# Django serves the whole website from one address.
FRONTEND_DIST = BASE_DIR / 'frontend_dist'
if FRONTEND_DIST.is_dir():
    WHITENOISE_ROOT = FRONTEND_DIST
# The app manifest (lets the site be added to a phone's home screen).
WHITENOISE_MIMETYPES = {'.webmanifest': 'application/manifest+json'}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# CORS: allow the React dev server to call the API.
# (The ngrok address does NOT belong here: Safaricom calls the server directly.)

CORS_ALLOWED_ORIGINS = [
    'http://localhost:5173',
    'http://127.0.0.1:5173',
    *env_list('CORS_ALLOWED_ORIGINS'),
]


# Email (prints emails to the terminal during development)

# Where contact-form messages are also emailed. Leave empty to only store them
# (they are always readable in the Django admin).
CONTACT_EMAIL = os.getenv('CONTACT_EMAIL', '')

# On a server set BREVO_API_KEY to send through Brevo's HTTPS API (works on hosts
# that block SMTP port 587), or EMAIL_HOST (and usually EMAIL_PORT, EMAIL_USER,
# EMAIL_PASSWORD) to send over SMTP, so verification and reset emails really go out.
if os.getenv('BREVO_API_KEY'):
    MAILERS = {
        'default': {
            'BACKEND': 'core.brevo_email.BrevoAPIEmailBackend',
            'OPTIONS': {'api_key': os.environ['BREVO_API_KEY']},
        },
    }
elif os.getenv('EMAIL_HOST'):
    MAILERS = {
        'default': {
            'BACKEND': 'django.core.mail.backends.smtp.EmailBackend',
            'OPTIONS': {
                'host': os.environ['EMAIL_HOST'],
                'port': int(os.getenv('EMAIL_PORT', '587')),
                'username': os.getenv('EMAIL_USER', ''),
                'password': os.getenv('EMAIL_PASSWORD', ''),
                'use_tls': os.getenv('EMAIL_USE_TLS', 'True') == 'True',
            },
        },
    }
else:
    MAILERS = {
        'default': {
            'BACKEND': 'django.core.mail.backends.console.EmailBackend',
        },
    }


# ---------------------------------------------------------------
# Authentication (django-allauth headless, session cookies)
# ---------------------------------------------------------------

AUTHENTICATION_BACKENDS = [
    'django.contrib.auth.backends.ModelBackend',  # admin login
    'allauth.account.auth_backends.AuthenticationBackend',
]

PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.Argon2PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2PasswordHasher',  # reads older hashes
]

# Email is the login. No usernames anywhere.
ACCOUNT_USER_MODEL_USERNAME_FIELD = None
ACCOUNT_LOGIN_METHODS = {'email'}
ACCOUNT_SIGNUP_FIELDS = ['email*', 'password1*']
ACCOUNT_EMAIL_VERIFICATION = 'mandatory'  # cannot log in until verified
ACCOUNT_EMAIL_SUBJECT_PREFIX = 'UwanjaOS: '  # instead of allauth's '[example.com] '
# Changing your email: the new address must be confirmed before it replaces the old
# one, and the password is asked again first (see the Profile page).
ACCOUNT_CHANGE_EMAIL = True
ACCOUNT_REAUTHENTICATION_REQUIRED = True

# Fully API-driven: allauth's own HTML pages are switched off.
HEADLESS_ONLY = True
HEADLESS_CLIENTS = ('browser',)

# Links inside verification and reset emails point at the React app.
FRONTEND_URL = os.getenv(
    'FRONTEND_URL',
    f'https://{PUBLIC_DOMAIN}' if PUBLIC_DOMAIN else 'http://localhost:5173',
)
HEADLESS_FRONTEND_URLS = {
    'account_confirm_email': f'{FRONTEND_URL}/account/verify-email/{{key}}',
    'account_reset_password': f'{FRONTEND_URL}/account/password/reset',
    'account_reset_password_from_key': f'{FRONTEND_URL}/account/password/reset/key/{{key}}',
    'account_signup': f'{FRONTEND_URL}/account/signup',
}

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# Uploaded files (club crests, player photos).
# Development: the media/ folder. On a server: a PRIVATE S3-compatible bucket
# (Cloudflare R2, AWS S3, Backblaze B2...). Files are never public: the site hands
# out short-lived signed links, so a player's photo cannot be guessed or shared.
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {
        'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'
        if DEBUG
        else 'whitenoise.storage.CompressedManifestStaticFilesStorage'
    },
}
if os.getenv('AWS_STORAGE_BUCKET_NAME'):
    from botocore.config import Config as S3ClientConfig

    STORAGES['default'] = {
        'BACKEND': 'storages.backends.s3.S3Storage',
        'OPTIONS': {
            'bucket_name': os.environ['AWS_STORAGE_BUCKET_NAME'],
            'access_key': os.getenv('AWS_ACCESS_KEY_ID'),
            'secret_key': os.getenv('AWS_SECRET_ACCESS_KEY'),
            'endpoint_url': os.getenv('AWS_S3_ENDPOINT_URL') or None,
            'region_name': os.getenv('AWS_S3_REGION_NAME', 'auto'),
            'signature_version': 's3v4',
            'querystring_auth': True,
            'querystring_expire': 3600,
            'default_acl': None,
            'file_overwrite': False,
            # Fail fast instead of hanging until the web worker is killed.
            'client_config': S3ClientConfig(
                connect_timeout=5, read_timeout=20, retries={'max_attempts': 2}
            ),
        },
    }

# On a server, send errors (with the full traceback) to the platform's log.
# In development Django already prints them in the terminal.
if not DEBUG:
    LOGGING = {
        'version': 1,
        'disable_existing_loggers': False,
        'formatters': {'plain': {'format': '[%(levelname)s] %(name)s: %(message)s'}},
        'handlers': {'console': {'class': 'logging.StreamHandler', 'formatter': 'plain'}},
        'root': {'handlers': ['console'], 'level': os.getenv('LOG_LEVEL', 'WARNING')},
    }

# Cookies and CSRF
CSRF_TRUSTED_ORIGINS = [FRONTEND_URL, *env_list('CSRF_TRUSTED_ORIGINS')]
SESSION_COOKIE_SECURE = not DEBUG   # HTTPS-only outside development
CSRF_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_SAMESITE = 'Lax'

# Behind Railway's HTTPS proxy
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_SSL_REDIRECT = os.getenv('SECURE_SSL_REDIRECT', 'True') == 'True'
    # Start small: a long HSTS time cannot be undone if the HTTPS setup breaks.
    SECURE_HSTS_SECONDS = int(os.getenv('SECURE_HSTS_SECONDS', '3600'))

DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', 'UwanjaOS <no-reply@uwanjaos.local>')

REST_FRAMEWORK = {
    # Session only. Basic auth is off.
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.SessionAuthentication',
    ],
}

# How many proxies sit in front of the app (Railway: 1). Needed so the contact-form
# rate limit sees each visitor's address and not the proxy's.
if os.getenv('NUM_PROXIES'):
    REST_FRAMEWORK['NUM_PROXIES'] = int(os.environ['NUM_PROXIES'])
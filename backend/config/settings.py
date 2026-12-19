"""
Django settings for UwanjaOS (config project).
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Load variables from backend/.env
load_dotenv(BASE_DIR / '.env')


# Core settings

SECRET_KEY = os.getenv(
    'SECRET_KEY',
    'django-insecure-dev-only-key-change-me',
)

DEBUG = os.getenv('DEBUG', 'True') == 'True'

# localhost for development, plus ngrok so Safaricom can reach the M-Pesa callback.
# The leading dot allows any ngrok-free.dev address, so a new tunnel needs no edit.
ALLOWED_HOSTS = [
    'localhost',
    '127.0.0.1',
    '.ngrok-free.dev',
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

WSGI_APPLICATION = 'config.wsgi.application'

AUTH_USER_MODEL = 'accounts.User'

# Database
# SQLite by default. Set USE_POSTGRES=True in .env to switch to PostgreSQL.

if os.getenv('USE_POSTGRES') == 'True':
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

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# CORS: allow the React dev server to call the API.
# (The ngrok address does NOT belong here: Safaricom calls the server directly.)

CORS_ALLOWED_ORIGINS = [
    'http://localhost:5173',
    'http://127.0.0.1:5173',
]


# Email (prints emails to the terminal during development)

# Where contact-form messages are also emailed. Leave empty to only store them
# (they are always readable in the Django admin).
CONTACT_EMAIL = os.getenv('CONTACT_EMAIL', '')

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

# Fully API-driven: allauth's own HTML pages are switched off.
HEADLESS_ONLY = True
HEADLESS_CLIENTS = ('browser',)

# Links inside verification and reset emails point at the React app.
FRONTEND_URL = os.getenv('FRONTEND_URL', 'http://localhost:5173')
HEADLESS_FRONTEND_URLS = {
    'account_confirm_email': f'{FRONTEND_URL}/account/verify-email/{{key}}',
    'account_reset_password': f'{FRONTEND_URL}/account/password/reset',
    'account_reset_password_from_key': f'{FRONTEND_URL}/account/password/reset/key/{{key}}',
    'account_signup': f'{FRONTEND_URL}/account/signup',
}

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# Cookies and CSRF
CSRF_TRUSTED_ORIGINS = [FRONTEND_URL]
SESSION_COOKIE_SECURE = not DEBUG   # HTTPS-only outside development
CSRF_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_SAMESITE = 'Lax'

DEFAULT_FROM_EMAIL = 'UwanjaOS <no-reply@uwanjaos.local>'

REST_FRAMEWORK = {
    # Session only. Basic auth is off.
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.SessionAuthentication',
    ],
}
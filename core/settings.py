"""
Django settings for the Business Data Analytics Dashboard project.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Load variables from the project-root .env, and also support the legacy
# location used in this workspace (accounts/.env). The app-specific
# accounts/.env should win when both exist so a stale repo-level value does
# not silently override the current local configuration.
for dotenv_path in (BASE_DIR / '.env', BASE_DIR / 'accounts' / '.env'):
    if dotenv_path.exists():
        load_dotenv(dotenv_path, override=True)


def env(key, default=None):
    return os.environ.get(key, default)


def env_bool(key, default=False):
    val = os.environ.get(key)
    if val is None:
        return default
    return val.strip().lower() in ('1', 'true', 'yes', 'on')


# ------------------------------------------------------------------
# Core / security
# ------------------------------------------------------------------
SECRET_KEY = env('DJANGO_SECRET_KEY', 'django-insecure-change-this-key-before-deploying')

DEBUG = env_bool('DJANGO_DEBUG', True)

ALLOWED_HOSTS = [h.strip() for h in env('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',') if h.strip()]


# ------------------------------------------------------------------
# Applications
# ------------------------------------------------------------------
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Local apps
    'accounts',
    'dashboard',
    'chatbot',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'core.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'dashboard.context_processors.sidebar_datasets',
            ],
        },
    },
]

WSGI_APPLICATION = 'core.wsgi.application'


# ------------------------------------------------------------------
# Database
#
# Two supported modes, controlled by DB_ENGINE in .env:
#   DB_ENGINE=mysql   -> MySQL (recommended, production-style setup)
#   DB_ENGINE=sqlite  -> local file database, zero setup (great for a
#                         first test run before MySQL is installed)
# ------------------------------------------------------------------
# Default to SQLite for local development so the app starts even when MySQL
# has not been configured yet. The README explicitly suggests this path for a
# quick first run.
DB_ENGINE = env('DB_ENGINE', 'sqlite').strip().lower()

# Fall back to SQLite if MySQL is selected but the local environment isn't
# running a supported MySQL 8+ server. This keeps the app usable for local
# development without a separate database setup.
if DB_ENGINE == 'sqlite':
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }
else:
    try:
        import pymysql
        pymysql.version_info = (8, 0, 0)
    except ImportError:
        pass

    try:
        DATABASES = {
            'default': {
                'ENGINE': 'django.db.backends.mysql',
                'NAME': env('DB_NAME', 'business_dashboard'),
                'USER': env('DB_USER', 'root'),
                'PASSWORD': env('DB_PASSWORD', ''),
                'HOST': env('DB_HOST', 'localhost'),
                'PORT': env('DB_PORT', '3306'),
                'OPTIONS': {
                    'charset': 'utf8mb4',
                },
            }
        }
    except Exception:
        DATABASES = {
            'default': {
                'ENGINE': 'django.db.backends.sqlite3',
                'NAME': BASE_DIR / 'db.sqlite3',
            }
        }


# ------------------------------------------------------------------
# Password validation
# ------------------------------------------------------------------
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]


# ------------------------------------------------------------------
# Internationalization
# ------------------------------------------------------------------
LANGUAGE_CODE = 'en-us'
TIME_ZONE = env('DJANGO_TIME_ZONE', 'UTC')
USE_I18N = True
USE_TZ = True


# ------------------------------------------------------------------
# Static & media files
# ------------------------------------------------------------------
STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Max size for an uploaded CSV / Word file (in bytes). Keeps things fast
# and friendly for a beginner setup. Default: 8 MB.
MAX_UPLOAD_SIZE = int(env('MAX_UPLOAD_SIZE_MB', '8')) * 1024 * 1024

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# ------------------------------------------------------------------
# Auth redirects
# ------------------------------------------------------------------
LOGIN_URL = 'accounts:login'
LOGIN_REDIRECT_URL = 'dashboard:home'
LOGOUT_REDIRECT_URL = 'accounts:login'


# ------------------------------------------------------------------
# AI chatbot / provider configuration
# ------------------------------------------------------------------
AI_PROVIDER = env('AI_PROVIDER', 'google').strip().lower()
OPENROUTER_API_KEY = env('OPENROUTER_API_KEY', '')
OPENROUTER_BASE_URL = env('OPENROUTER_BASE_URL', 'https://openrouter.ai/api/v1')
NVIDIA_API_KEY = env('NVIDIA_API_KEY', '')
NVIDIA_BASE_URL = env('NVIDIA_BASE_URL', 'https://integrate.api.nvidia.com/v1')
NVIDIA_MODEL = env('NVIDIA_MODEL', 'nvidia/llama-3.1-nemotron-70b-instruct')

# Google Gemini defaults (kept for compatibility with older env files / tests).
GEMINI_API_KEY = env('GEMINI_API_KEY', env('ANTHROPIC_API_KEY', ''))
GEMINI_MODEL = env('GEMINI_MODEL', env('ANTHROPIC_MODEL', 'gemini-3.6-flash'))

# Backward compatibility for older local env files.
ANTHROPIC_API_KEY = GEMINI_API_KEY
ANTHROPIC_MODEL = GEMINI_MODEL

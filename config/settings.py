"""Configuración de SECACACAO (Django). Todo lo sensible viene de variables de entorno / archivo .env."""
import os
from pathlib import Path

import dj_database_url
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')


def env_bool(nombre, defecto=False):
    return os.environ.get(nombre, str(defecto)).strip().lower() in ('1', 'true', 'si', 'sí', 'yes')


DEBUG = env_bool('DJANGO_DEBUG', True)
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY') or ('dev-inseguro-solo-pruebas' if DEBUG else '')
if not SECRET_KEY:
    raise RuntimeError('Falta DJANGO_SECRET_KEY en el archivo .env')

_render = os.environ.get('RENDER_EXTERNAL_HOSTNAME', '').strip()  # lo pone Render solo
SITE_URL = os.environ.get('SITE_URL', ('https://' + _render) if _render else 'http://localhost:8000').rstrip('/')
ALLOWED_HOSTS = [h.strip() for h in os.environ.get('ALLOWED_HOSTS', 'localhost,127.0.0.1,[::1]').split(',') if h.strip()]
CSRF_TRUSTED_ORIGINS = [o.strip() for o in os.environ.get('CSRF_TRUSTED_ORIGINS', '').split(',') if o.strip()]
if _render:
    ALLOWED_HOSTS.append(_render)
    CSRF_TRUSTED_ORIGINS.append('https://' + _render)

# Etiqueta de Google (opcional): GTM-XXXXXXX o G-XXXXXXXXXX
GTM_ID = os.environ.get('GTM_ID', '').strip()
# La ruta del sitio de administración de Django se puede cambiar para que no sea /admin/ (menos ataques automáticos)
ADMIN_URL = os.environ.get('ADMIN_URL', 'gestion-django/').strip('/') + '/'

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'cacao',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'cacao.seguridad.CabecerasSeguridad',
]

ROOT_URLCONF = 'config.urls'
WSGI_APPLICATION = 'config.wsgi.application'

TEMPLATES = [{
    'BACKEND': 'django.template.backends.django.DjangoTemplates',
    'DIRS': [],
    'APP_DIRS': True,
    'OPTIONS': {'context_processors': [
        'django.template.context_processors.request',
        'django.contrib.auth.context_processors.auth',
        'django.contrib.messages.context_processors.messages',
        'cacao.context_processors.cabecera',
        'cacao.context_processors.sitio',
    ]},
}]

# Base de datos: Postgres de Supabase (Session pooler) con variables DB_*; o DATABASE_URL; o SQLite local.
_url = os.environ.get('DATABASE_URL', '').strip()
if os.environ.get('DB_HOST', '').strip():
    DATABASES = {'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.environ.get('DB_NAME', 'postgres').strip(),
        'USER': os.environ.get('DB_USER', 'postgres').strip(),
        'PASSWORD': os.environ.get('DB_PASSWORD', ''),
        'HOST': os.environ['DB_HOST'].strip(),
        'PORT': os.environ.get('DB_PORT', '5432').strip(),
        'CONN_MAX_AGE': 60,
        'OPTIONS': {'sslmode': 'require'},
    }}
elif _url:
    DATABASES = {'default': dj_database_url.parse(_url, conn_max_age=60)}
else:
    DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': BASE_DIR / 'db.sqlite3'}}

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 8}},
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'es-ec'
TIME_ZONE = 'America/Guayaquil'  # Ecuador continental (RNF-10)
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage'},
}
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

LOGIN_URL = 'ingresar'
LOGIN_REDIRECT_URL = 'panel'
LOGOUT_REDIRECT_URL = 'ingresar'
SESSION_COOKIE_AGE = 60 * 60 * 24 * 30
PASSWORD_RESET_TIMEOUT = 60 * 60 * 24 * 3  # los enlaces de los correos duran 3 días

# Correo: SMTP real si hay usuario configurado; si no, se imprime en la terminal.
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '').strip()
BREVO_API_KEY = os.environ.get('BREVO_API_KEY', '').strip()
if BREVO_API_KEY:
    EMAIL_BACKEND = 'cacao.correo_brevo.BrevoBackend'  # API HTTPS: funciona donde el SMTP está bloqueado
elif EMAIL_HOST_USER:
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
    EMAIL_HOST = os.environ.get('EMAIL_HOST', 'smtp.gmail.com')
    EMAIL_PORT = int(os.environ.get('EMAIL_PORT', '587'))
    EMAIL_USE_TLS = env_bool('EMAIL_USE_TLS', True)
    EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '').replace(' ', '')
    EMAIL_TIMEOUT = 15
elif os.environ.get('EMAIL_FILE_PATH'):
    EMAIL_BACKEND = 'django.core.mail.backends.filebased.EmailBackend'  # pruebas: guarda cada correo en un archivo
    EMAIL_FILE_PATH = os.environ['EMAIL_FILE_PATH']
else:
    EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', EMAIL_HOST_USER or 'SECACACAO <no-responder@secacacao.local>')

# Seguridad (siempre)
X_FRAME_OPTIONS = 'DENY'
SECURE_CONTENT_TYPE_NOSNIFF = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SAMESITE = 'Lax'
DATA_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024

if not DEBUG:
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_SSL_REDIRECT = env_bool('SECURE_SSL_REDIRECT', True)
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

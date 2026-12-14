import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

import dj_database_url
from dotenv import load_dotenv
from django.core.validators import URLValidator

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
PRODUCTION = os.getenv("ENVIRONMENT") == "production"
# Nunca liga o modo de depuração no Render, mesmo se ENVIRONMENT faltar
# (o Render define RENDER=true em todo serviço). A página de erro do modo
# de depuração mostra configurações e trechos de código para qualquer visitante.
DEBUG = not PRODUCTION and os.getenv("RENDER") != "true"
SECRET_KEY = os.environ["SECRET_KEY"]
if not SECRET_KEY or PRODUCTION and (len(SECRET_KEY) < 50 or len(set(SECRET_KEY)) < 5):
    raise ValueError(
        "Configure SECRET_KEY com uma chave aleatória de pelo menos 50 caracteres."
    )
ALLOWED_HOSTS = os.getenv(
    "ALLOWED_HOSTS", "" if PRODUCTION else "localhost,127.0.0.1"
).split(",")
if host := os.getenv("RENDER_EXTERNAL_HOSTNAME"):
    ALLOWED_HOSTS.append(host)
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "").strip().rstrip("/")
if not PUBLIC_BASE_URL:
    if host:
        PUBLIC_BASE_URL = f"https://{host}"
    elif not PRODUCTION:
        PUBLIC_BASE_URL = "http://127.0.0.1:8000"
if PUBLIC_BASE_URL:
    URLValidator(schemes=["https"] if PRODUCTION else ["https", "http"])(PUBLIC_BASE_URL)
    origin = urlsplit(PUBLIC_BASE_URL)
    if origin.username is not None or origin.path or origin.query or origin.fragment:
        raise ValueError("PUBLIC_BASE_URL deve conter apenas o protocolo e o endereço do site.")
CSRF_TRUSTED_ORIGINS = list(
    filter(None, os.getenv("CSRF_TRUSTED_ORIGINS", "").split(","))
)
DATABASES = {
    "default": dj_database_url.parse(
        os.environ["DATABASE_URL"], conn_max_age=60, conn_health_checks=True
    )
}
if test_name := os.getenv("TEST_DATABASE_NAME"):
    DATABASES["default"]["TEST"] = {"NAME": test_name}
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "catalogo",
    "contas",
    "painel",
]
AUTH_USER_MODEL = "contas.Pessoa"
MIDDLEWARE = [
    "config.security.Health",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "config.security.Headers",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "config.security.LimiteAcessos",
    "django.contrib.messages.middleware.MessageMiddleware",
    "contas.middleware.PasswordChange",
    "contas.middleware.PainelInativo",
]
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
                "catalogo.context.store",
            ]
        },
    }
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Cuiaba"
USE_TZ = True
USE_I18N = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
STATIC_URL = "/assets/"
STATIC_ROOT = BASE_DIR / "collected"
STATICFILES_DIRS = [BASE_DIR / "assets"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}
MEDIA_ROOT = Path(os.getenv("MEDIA_ROOT", BASE_DIR / "media"))
MEDIA_URL = "/uploads/"
if os.getenv("MIDIAS_NO_BANCO") == "1":
    STORAGES["default"] = {"BACKEND": "catalogo.storage.MidiaNoBanco"}
SECURE_SSL_REDIRECT = SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = PRODUCTION
SECURE_HSTS_SECONDS = 31536000 if PRODUCTION else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = SECURE_HSTS_PRELOAD = PRODUCTION
TRUST_PROXY = os.getenv("TRUST_PROXY_HTTPS") == "1"
if TRUST_PROXY:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_HTTPONLY = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
MESSAGE_STORAGE = "django.contrib.messages.storage.session.SessionStorage"
CSRF_USE_SESSIONS = True
SESSION_COOKIE_NAME = "farmarela_sessao"
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "contas.hashers.LegacyBCrypt",
]
MIDDLEWARE.append("django.middleware.clickjacking.XFrameOptionsMiddleware")
CSRF_HEADER_NAME = "HTTP_X_CSRF_TOKEN"
# Acessos por minuto, por IP, de quem não está logado (config.security.LimiteAcessos).
# 0 desliga. Nos testes fica desligado, salvo quando o próprio teste o liga.
LIMITE_ACESSOS_POR_MINUTO = (
    0 if sys.argv[1:2] == ["test"] else int(os.getenv("LIMITE_ACESSOS_POR_MINUTO", "120"))
)
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation." + name}
    for name in (
        "UserAttributeSimilarityValidator",
        "MinimumLengthValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
    )
]
LOGIN_URL = "/entrar.php"
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = os.getenv("EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_USE_TLS = True
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "farmarela@localhost")
PASSWORD_RESET_TIMEOUT = 3600

# Painel: a sessão de administrador expira depois deste tempo sem uso (segundos).
ADMIN_INATIVIDADE = int(os.getenv("ADMIN_INATIVIDADE", "7200"))

# Registro de erros no log do servidor (no Render: aba Logs).
# Sem isto, com DEBUG desligado o Django só envia os erros 500 por e-mail
# para ADMINS, que está vazio, e o motivo da falha se perdia.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"simples": {"format": "{asctime} {levelname} {name}: {message}", "style": "{"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "simples"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
    "loggers": {
        "django": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "django.request": {"handlers": ["console"], "level": "ERROR", "propagate": False},
    },
}

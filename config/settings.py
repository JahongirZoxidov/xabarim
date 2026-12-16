from pathlib import Path
import os, json, secrets

BASE_DIR = Path(__file__).resolve().parent.parent
key = BASE_DIR / ".secret"
if "DJANGO_SECRET_KEY" not in os.environ and not key.exists():
    try:
        with os.fdopen(
            os.open(key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w"
        ) as f:
            f.write(secrets.token_urlsafe(64))
    except FileExistsError:
        pass
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY") or key.read_text().strip()
DEBUG = False
HOST = "xabarim.pythonanywhere.com"
PRODUCTION = os.getenv("XABARIM_HTTPS") == "1"
ALLOWED_HOSTS = [HOST] if PRODUCTION else [HOST, "127.0.0.1", "localhost", "testserver"]
CSRF_TRUSTED_ORIGINS = ["https://" + HOST]
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = PRODUCTION
SESSION_COOKIE_NAME = "xabarim_sid"
SESSION_COOKIE_AGE = 7 * 86400
if PRODUCTION:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 3600
INSTALLED_APPS = [
    "django.contrib." + a
    for a in ["admin", "auth", "contenttypes", "sessions", "messages", "staticfiles"]
] + ["chat"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [
    dict(
        BACKEND="django.template.backends.django.DjangoTemplates",
        DIRS=[BASE_DIR / "templates"],
        APP_DIRS=True,
        OPTIONS={
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    )
]
WSGI_APPLICATION = "config.wsgi.application"
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "xabarim.sqlite3",
        "OPTIONS": {"timeout": 15, "transaction_mode": "IMMEDIATE"},
    }
}
AUTH_USER_MODEL = "chat.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation." + n}
    for n in [
        "UserAttributeSimilarityValidator",
        "MinimumLengthValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
    ]
]
TIME_ZONE = "Asia/Tashkent"
LANGUAGE_CODE = "uz"
USE_TZ = True
STATIC_URL = "/xabarim-static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
ICE = json.loads(os.getenv("ICE", "[]"))

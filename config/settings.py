"""Django settings for TGV MAX Explorer.

Configuration via variables d'environnement (voir .env.example).
"""

import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Charge un fichier .env minimaliste (KEY=VALUE) sans dépendance externe."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv(BASE_DIR / ".env")


def env_bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).lower() in {"1", "true", "yes", "on"}


SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY", "django-insecure-dev-only-change-me-in-production"
)
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = [h for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "trains",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "trains.services.autosync.AutoSyncMiddleware",
]

ROOT_URLCONF = "config.urls"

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
                "trains.context_processors.last_sync",
                "trains.context_processors.map_tiles",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / os.environ.get("SQLITE_PATH", "db.sqlite3"),
        # La synchro automatique écrit pendant que le site lit : on attend un peu
        # plutôt que d'échouer avec « database is locked ».
        "OPTIONS": {"timeout": 30},
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "Europe/Paris"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- E-mails (alertes) -------------------------------------------------------
# En local, les e-mails s'affichent dans la console. Renseigne EMAIL_HOST etc.
# pour un vrai envoi SMTP.
if os.environ.get("EMAIL_HOST"):
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = os.environ["EMAIL_HOST"]
    EMAIL_PORT = int(os.environ.get("EMAIL_PORT", 587))
    EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
    EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
    EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "TGV MAX Explorer <noreply@localhost>")
SITE_URL = os.environ.get("SITE_URL", "http://127.0.0.1:8000")

# --- TGV MAX ------------------------------------------------------------------
TGVMAX_API_BASE = os.environ.get(
    "TGVMAX_API_BASE", "https://ressources.data.sncf.com/api/explore/v2.1"
)
TGVMAX_DATASET = os.environ.get("TGVMAX_DATASET", "tgvmax")
# Synchro automatique : si la dernière synchro a plus de N heures, une visite
# la relance en arrière-plan. 0 = désactivée (tâche planifiée à la place).
AUTO_SYNC_MAX_AGE_HOURS = float(os.environ.get("AUTO_SYNC_MAX_AGE_HOURS", 12))
AUTO_SYNC_RETRY_MINUTES = int(os.environ.get("AUTO_SYNC_RETRY_MINUTES", 30))
AUTO_SYNC_ENABLED = env_bool("AUTO_SYNC", True) and "test" not in sys.argv[1:2]
# Correspondances : temps minimum / maximum en gare (minutes)
CONNECTION_MIN_MINUTES = int(os.environ.get("CONNECTION_MIN_MINUTES", 20))
CONNECTION_MAX_MINUTES = int(os.environ.get("CONNECTION_MAX_MINUTES", 120))

# --- Fond de carte -------------------------------------------------------------
# CARTO exige une clé API (gratuite) depuis août 2026 : https://carto.com/basemaps/apikey/
# Sans clé, on utilise les tuiles OpenStreetMap standard (aucune clé requise).
CARTO_API_KEY = os.environ.get("CARTO_API_KEY", "")
CARTO_STYLE = os.environ.get("CARTO_STYLE", "light_all")  # light_all, voyager, dark_all
if CARTO_API_KEY:
    MAP_TILE_URL = (
        f"https://{{s}}.basemaps.cartocdn.com/rastertiles/{CARTO_STYLE}/{{z}}/{{x}}/{{y}}{{r}}.png"
        f"?key={CARTO_API_KEY}"
    )
    MAP_TILE_ATTRIBUTION = (
        '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> '
        '&copy; <a href="https://carto.com/attributions">CARTO</a>'
    )
    MAP_TILE_SUBDOMAINS = "abcd"
else:
    MAP_TILE_URL = os.environ.get("MAP_TILE_URL", "https://tile.openstreetmap.org/{z}/{x}/{y}.png")
    MAP_TILE_ATTRIBUTION = os.environ.get(
        "MAP_TILE_ATTRIBUTION",
        '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    )
    MAP_TILE_SUBDOMAINS = ""

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {"trains": {"handlers": ["console"], "level": "INFO"}},
}

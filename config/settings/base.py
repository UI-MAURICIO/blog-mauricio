from datetime import timedelta
import os
from pathlib import Path
import sys

from csp.constants import NONE, SELF, UNSAFE_INLINE


BASE_DIR = Path(__file__).resolve().parents[2]


def _cargar_env_local(ruta_env):
    """Carga variables desde .env local sin sobrescribir entorno ni contaminar tests."""
    if "test" in sys.argv or not ruta_env.is_file():
        return
    try:
        for linea in ruta_env.read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if not linea or linea.startswith("#") or "=" not in linea:
                continue
            clave, valor = linea.split("=", 1)
            clave = clave.strip()
            valor = valor.strip()
            if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in {"'", '"'}:
                valor = valor[1:-1]
            if clave:
                os.environ.setdefault(clave, valor)
    except OSError:
        pass


_cargar_env_local(BASE_DIR / ".env")

SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "clave-insegura-solo-para-desarrollo-local",
)
DEBUG = False
ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get(
        "DJANGO_ALLOWED_HOSTS",
        "localhost,127.0.0.1",
    ).split(",")
    if host.strip()
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sitemaps",
    "axes",
    "csp",
    "django_otp",
    "django_otp.plugins.otp_totp",
    "django_otp.plugins.otp_static",
    "aplicaciones.catalogo.apps.CatalogoConfig",
    "aplicaciones.inicio.apps.InicioConfig",
    "aplicaciones.publicaciones.apps.PublicacionesConfig",
    "aplicaciones.proyectos.apps.ProyectosConfig",
    "aplicaciones.servicios.apps.ServiciosConfig",
    "aplicaciones.buscador.apps.BuscadorConfig",
    "aplicaciones.contacto.apps.ContactoConfig",
    "aplicaciones.panel.apps.PanelConfig",
    "aplicaciones.usuarios.apps.UsuariosConfig",
    "aplicaciones.pagos.apps.PagosConfig",
]

AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "django.contrib.auth.backends.ModelBackend",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.gzip.GZipMiddleware",
    "csp.middleware.CSPMiddleware",
    "config.ratelimit.RateLimitMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django_otp.middleware.OTPMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "axes.middleware.AxesMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "plantillas"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "aplicaciones.catalogo.context_processors.menu_catalogo",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASE_ENGINE = os.environ.get(
    "DJANGO_DB_ENGINE",
    "django.db.backends.sqlite3",
)
DATABASES = {
    "default": {
        "ENGINE": DATABASE_ENGINE,
        "NAME": os.environ.get("DJANGO_DB_NAME", str(BASE_DIR / "db.sqlite3")),
    }
}
if DATABASE_ENGINE == "django.db.backends.sqlite3":
    DATABASES["default"]["OPTIONS"] = {
        "timeout": int(os.environ.get("DJANGO_SQLITE_TIMEOUT", "20")),
    }
else:
    DATABASES["default"].update({
        "USER": os.environ.get("DJANGO_DB_USER", ""),
        "PASSWORD": os.environ.get("DJANGO_DB_PASSWORD", ""),
        "HOST": os.environ.get("DJANGO_DB_HOST", ""),
        "PORT": os.environ.get("DJANGO_DB_PORT", ""),
        "CONN_MAX_AGE": int(os.environ.get("DJANGO_DB_CONN_MAX_AGE", "60")),
        "CONN_HEALTH_CHECKS": True,
    })

RATELIMIT_ENABLED = (
    os.environ.get("DJANGO_RATELIMIT_ENABLED", "true").lower() in {"1", "true", "yes"}
)
ALERTAS_ASYNC = (
    "test" not in sys.argv
    and os.environ.get("DJANGO_ALERTAS_ASYNC", "true").lower() in {"1", "true", "yes"}
)

CACHE_URL = os.environ.get("DJANGO_CACHE_URL", "locmem://")
if CACHE_URL.startswith("redis://") or CACHE_URL.startswith("rediss://"):
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": CACHE_URL,
            "OPTIONS": {"max_connections": 20},
            "TIMEOUT": int(os.environ.get("DJANGO_CACHE_TIMEOUT", "300")),
        }
    }
else:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "mauricio-studio",
            "TIMEOUT": int(os.environ.get("DJANGO_CACHE_TIMEOUT", "300")),
        }
    }

SESSION_ENGINE = os.environ.get(
    "DJANGO_SESSION_ENGINE",
    "django.contrib.sessions.backends.db",
)

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

LANGUAGE_CODE = "es"
LANGUAGES = [("es", "Español")]
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

# Límites de carga alineados debajo del tope de 100 MB de Cloudflare
DATA_UPLOAD_MAX_MEMORY_SIZE = 95 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "recursos"]
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "archivos"

LOGOUT_REDIRECT_URL = "panel:login"

# Correo electrónico (SMTP en producción / consola por defecto en desarrollo)
EMAIL_HOST = os.environ.get("DJANGO_EMAIL_HOST", "")
EMAIL_PORT = int(os.environ.get("DJANGO_EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("DJANGO_EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("DJANGO_EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.environ.get("DJANGO_EMAIL_USE_TLS", "true").lower() in {"1", "true", "yes"}
EMAIL_USE_SSL = os.environ.get("DJANGO_EMAIL_USE_SSL", "false").lower() in {"1", "true", "yes"}
EMAIL_BACKEND = os.environ.get(
    "DJANGO_EMAIL_BACKEND",
    (
        "django.core.mail.backends.smtp.EmailBackend"
        if EMAIL_HOST
        else "django.core.mail.backends.console.EmailBackend"
    ),
)
DEFAULT_FROM_EMAIL = os.environ.get(
    "DJANGO_DEFAULT_FROM_EMAIL",
    "Impulso Digital <no-reply@impulsodigital.com.de>",
)
CONTACTO_NOTIFICACION_EMAIL = os.environ.get("DJANGO_CONTACTO_NOTIFICACION_EMAIL", "")

# Canales externos del estudio (WhatsApp y redes sociales)
SITE_CANONICAL_URL = os.environ.get("DJANGO_SITE_URL", "https://impulsodigital.com.de").strip().rstrip("/")
STUDIO_WHATSAPP_NUMBER = os.environ.get("STUDIO_WHATSAPP_NUMBER", "584241337866")
STUDIO_SOCIAL_INSTAGRAM = os.environ.get("STUDIO_SOCIAL_INSTAGRAM", "")
STUDIO_SOCIAL_TELEGRAM = os.environ.get("STUDIO_SOCIAL_TELEGRAM", "")
STUDIO_SOCIAL_FACEBOOK = os.environ.get("STUDIO_SOCIAL_FACEBOOK", "")
STUDIO_SOCIAL_TIKTOK = os.environ.get("STUDIO_SOCIAL_TIKTOK", "")
STUDIO_SOCIAL_LINKEDIN = os.environ.get("STUDIO_SOCIAL_LINKEDIN", "")
STUDIO_SOCIAL_YOUTUBE = os.environ.get("STUDIO_SOCIAL_YOUTUBE", "")
STUDIO_SOCIAL_X = os.environ.get("STUDIO_SOCIAL_X", "")

# Asistente comercial con Google Gemini API (opcional; sin clave usa el motor local)
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash").strip() or "gemini-3.8-flash"
GEMINI_TIMEOUT_MS = int(os.environ.get("GEMINI_TIMEOUT_MS", "12000"))

# Pasarela de pagos híbrida (Stripe + PayPal; sin claves usa modo Sandbox local)
STRIPE_PUBLISHABLE_KEY = os.environ.get("STRIPE_PUBLISHABLE_KEY", "").strip()
STRIPE_SECRET_KEY = os.environ.get("STRIPE_SECRET_KEY", "").strip()
STRIPE_WEBHOOK_SECRET = os.environ.get("STRIPE_WEBHOOK_SECRET", "").strip()
PAYPAL_CLIENT_ID = os.environ.get("PAYPAL_CLIENT_ID", "").strip()
PAYPAL_CLIENT_SECRET = os.environ.get("PAYPAL_CLIENT_SECRET", "").strip()
PAYPAL_MODE = os.environ.get("PAYPAL_MODE", "sandbox").strip().lower() or "sandbox"

# Alertas instantáneas al teléfono y WhatsApp (Meta Cloud API, CallMeBot, Telegram, ntfy, Webhook)
WHATSAPP_API_VERSION = os.environ.get("WHATSAPP_API_VERSION", "v22.0").strip() or "v22.0"
WHATSAPP_PHONE_NUMBER_ID = os.environ.get("WHATSAPP_PHONE_NUMBER_ID", "").strip()
WHATSAPP_ACCESS_TOKEN = os.environ.get("WHATSAPP_ACCESS_TOKEN", "").strip()
WHATSAPP_ALERT_TO = os.environ.get("WHATSAPP_ALERT_TO", "").strip()
WHATSAPP_TEMPLATE_NAME = os.environ.get("WHATSAPP_TEMPLATE_NAME", "").strip()
WHATSAPP_TEMPLATE_LANG = os.environ.get("WHATSAPP_TEMPLATE_LANG", "es").strip() or "es"
CALLMEBOT_WHATSAPP_PHONE = os.environ.get("CALLMEBOT_WHATSAPP_PHONE", "").strip()
CALLMEBOT_API_KEY = os.environ.get("CALLMEBOT_API_KEY", "").strip()
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
NTFY_TOPIC_URL = os.environ.get("NTFY_TOPIC_URL", "").strip()
NTFY_ACCESS_TOKEN = os.environ.get("NTFY_ACCESS_TOKEN", "").strip()
ALERT_WEBHOOK_URL = os.environ.get("ALERT_WEBHOOK_URL", "").strip()
ALERT_WEBHOOK_TOKEN = os.environ.get("ALERT_WEBHOOK_TOKEN", "").strip()

# ---------------------------------------------------------------------------
# Capas de ciberseguridad: Cookies, Cabeceras, django-axes, django-csp, 2FA OTP
# ---------------------------------------------------------------------------
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
X_FRAME_OPTIONS = "DENY"

# django-axes (protección contra fuerza bruta en autenticaciones)
AXES_ENABLED = os.environ.get("DJANGO_AXES_ENABLED", "true").lower() in {"1", "true", "yes"}
AXES_FAILURE_LIMIT = int(os.environ.get("DJANGO_AXES_FAILURE_LIMIT", "5"))
AXES_COOLOFF_TIME = timedelta(minutes=int(os.environ.get("DJANGO_AXES_COOLOFF_MINUTES", "30")))
AXES_LOCKOUT_PARAMETERS = ["username", "ip_address"]
AXES_IPWARE_META_PRECEDENCE_ORDER = (
    "HTTP_CF_CONNECTING_IP",
    "HTTP_X_FORWARDED_FOR",
    "REMOTE_ADDR",
)
AXES_RESET_ON_SUCCESS = True
AXES_ENABLE_ACCESS_FAILURE_LOG = True
AXES_HTTP_RESPONSE_CODE = 429
AXES_LOCKOUT_TEMPLATE = "seguridad/bloqueo_temporal.html"
AXES_VERBOSE = False

# django-csp 4.x (Content Security Policy estricta compatible con el sitio y QR 2FA)
CONTENT_SECURITY_POLICY = {
    "DIRECTIVES": {
        "default-src": [SELF],
        "script-src": [SELF, UNSAFE_INLINE, "https://static.cloudflareinsights.com"],
        "style-src": [SELF, UNSAFE_INLINE],
        "img-src": [SELF, "data:", "blob:"],
        "media-src": [SELF, "blob:"],
        "font-src": [SELF, "data:"],
        "connect-src": [SELF, "https://cloudflareinsights.com"],
        "object-src": [NONE],
        "base-uri": [SELF],
        "form-action": [
            SELF,
            "https://checkout.stripe.com",
            "https://www.paypal.com",
            "https://www.sandbox.paypal.com",
        ],
        "frame-ancestors": [NONE],
    }
}

# django-otp (2FA TOTP para /admin/)
OTP_TOTP_ISSUER = os.environ.get("DJANGO_OTP_ISSUER", "Impulso Digital")
OTP_ADMIN_ENFORCE_UNENROLLED = (
    os.environ.get("DJANGO_OTP_ENFORCE_UNENROLLED", "true").lower() in {"1", "true", "yes"}
)

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

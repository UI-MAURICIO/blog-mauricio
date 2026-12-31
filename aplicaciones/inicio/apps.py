from django.apps import AppConfig
from django.conf import settings
from django.core.checks import Tags, Warning, register


@register(Tags.security, deploy=True)
def verificar_url_canonica_produccion(app_configs, **kwargs):
    site_url = (getattr(settings, "SITE_CANONICAL_URL", "") or "").strip()
    inseguros = ("localhost", "127.0.0.1", "192.168.", "10.", "172.")
    if not site_url.startswith("https://") or any(h in site_url for h in inseguros):
        return [
            Warning(
                "SITE_CANONICAL_URL (DJANGO_SITE_URL) no es un dominio HTTPS público válido.",
                hint=(
                    "Define DJANGO_SITE_URL=https://impulsodigital.com.de en tu archivo .env "
                    "para evitar fugas de IP local en robots.txt, sitemap.xml, canonicals y JSON-LD."
                ),
                id="impulsodigital.W001",
            )
        ]
    return []


class InicioConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "aplicaciones.inicio"
    verbose_name = "Inicio"

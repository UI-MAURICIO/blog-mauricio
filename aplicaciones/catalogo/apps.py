from django.apps import AppConfig


class CatalogoConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "aplicaciones.catalogo"
    verbose_name = "Taxonomías y recursos"

    def ready(self):
        from . import signals

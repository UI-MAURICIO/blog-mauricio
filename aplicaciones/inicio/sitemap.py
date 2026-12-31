from django.conf import settings
from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from aplicaciones.catalogo.models import Producto
from aplicaciones.proyectos.models import Proyecto
from aplicaciones.publicaciones.models import Publicacion
from aplicaciones.servicios.models import Servicio


class _HttpsSitemap(Sitemap):
    @property
    def protocol(self):
        return "https" if not settings.DEBUG else None


class PaginasPrincipalesSitemap(_HttpsSitemap):
    changefreq = "weekly"

    def items(self):
        return [
            ("inicio:principal", 1.0),
            ("catalogo:lista", 0.9),
            ("servicios:lista", 0.9),
            ("proyectos:lista", 0.8),
            ("publicaciones:lista", 0.8),
            ("catalogo:galeria", 0.7),
            ("contacto:formulario", 0.8),
        ]

    def location(self, item):
        return reverse(item[0])

    def priority(self, item):
        return item[1]


class PublicacionesSitemap(_HttpsSitemap):
    changefreq = "weekly"
    priority = 0.7

    def items(self):
        return Publicacion.objects.publicados().only(
            "slug",
            "actualizado",
        )

    def lastmod(self, objeto):
        return objeto.actualizado


class ProyectosSitemap(_HttpsSitemap):
    changefreq = "monthly"
    priority = 0.7

    def items(self):
        return Proyecto.objects.publicados().only("slug", "actualizado")

    def lastmod(self, objeto):
        return objeto.actualizado


class ServiciosSitemap(_HttpsSitemap):
    changefreq = "monthly"
    priority = 0.7

    def items(self):
        return Servicio.objects.publicados().only("slug", "actualizado")

    def lastmod(self, objeto):
        return objeto.actualizado


class ProductosSitemap(_HttpsSitemap):
    changefreq = "weekly"
    priority = 0.8

    def items(self):
        return Producto.objects.filter(activo=True).only("slug", "actualizado")

    def lastmod(self, objeto):
        return objeto.actualizado

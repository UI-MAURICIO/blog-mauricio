from django.views.generic import TemplateView

from aplicaciones.catalogo.consultas import filtrar_videos
from aplicaciones.catalogo.models import Producto, Recurso
from aplicaciones.proyectos.models import Proyecto
from aplicaciones.publicaciones.models import Publicacion
from aplicaciones.servicios.models import Servicio


class InicioView(TemplateView):
    template_name = "inicio/inicio.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["publicaciones"] = Publicacion.objects.publicados().prefetch_related("categorias")[:3]
        context["proyectos"] = Proyecto.objects.publicados().prefetch_related("categorias")[:3]
        context["servicios"] = Servicio.objects.publicados().prefetch_related("categorias")[:3]
        context["productos_destacados"] = Producto.objects.filter(
            activo=True,
            destacado=True,
        ).select_related("categoria", "imagen")[:3]
        context["catalogo_portada"] = Producto.objects.filter(
            activo=True,
        ).select_related("categoria", "imagen")[:3]
        context["videos_estudio"] = filtrar_videos(
            Recurso.objects.filter(publicado=True).order_by("orden", "-creado")
        )[:2]
        context["resumen_inicio"] = {
            "productos": Producto.objects.filter(activo=True).count(),
            "proyectos": Proyecto.objects.publicados().count(),
            "servicios": Servicio.objects.publicados().count(),
            "publicaciones": Publicacion.objects.publicados().count(),
        }
        return context

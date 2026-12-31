from aplicaciones.catalogo.views import DetalleContenidoView, ListaContenidoView

from .models import Proyecto


class ListaProyectosView(ListaContenidoView):
    model = Proyecto
    template_name = "catalogo/lista.html"
    context_object_name = "proyectos"
    extra_context = {
        "eyebrow_seccion": "Portafolio seleccionado",
        "titulo_seccion": "Proyectos",
        "titulo_seo": "Proyectos de Sistemas, Web y Packaging | Impulso Digital",
        "descripcion_seccion": "Casos reales de ingeniería de sistemas, plataformas web, packaging y automatización comercial.",
        "descripcion_seo": "Explora proyectos reales de ingeniería de sistemas, desarrollo web a medida, diseño de packaging y soluciones digitales construidas por Impulso Digital.",
        "etiqueta_tarjeta": "Proyecto",
    }


class DetalleProyectoView(DetalleContenidoView):
    model = Proyecto
    template_name = "proyectos/detalle.html"
    context_object_name = "proyecto"
    lista_url_name = "proyectos:lista"
    seccion = "proyectos"
    tipo_contenido = "Proyecto"

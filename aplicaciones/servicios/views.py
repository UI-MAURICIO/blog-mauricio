from aplicaciones.catalogo.agente_faq import (
    PREGUNTAS_FRECUENTES,
    construir_canales_inmediatos,
)
from aplicaciones.catalogo.views import DetalleContenidoView, ListaContenidoView

from .models import Servicio


class ListaServiciosView(ListaContenidoView):
    model = Servicio
    template_name = "catalogo/lista.html"
    context_object_name = "servicios"
    extra_context = {
        "eyebrow_seccion": "Servicios profesionales",
        "titulo_seccion": "Servicios",
        "titulo_seo": "Servicios de Desarrollo Web y Packaging | Impulso Digital",
        "descripcion_seccion": "Acompañamiento en ingeniería de sistemas, desarrollo web, packaging y soluciones digitales a medida.",
        "descripcion_seo": "Servicios de ingeniería de sistemas, desarrollo web, ERP/CRM, diseño de packaging y soluciones digitales a medida con alcance y presupuesto en USD.",
        "etiqueta_tarjeta": "Servicio",
        "preguntas_frecuentes": PREGUNTAS_FRECUENTES,
    }


class DetalleServicioView(DetalleContenidoView):
    model = Servicio
    template_name = "servicios/detalle.html"
    context_object_name = "servicio"
    lista_url_name = "servicios:lista"
    seccion = "servicios"
    tipo_contenido = "Servicio"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        canales = construir_canales_inmediatos(titulo_contexto=self.object.titulo)
        whatsapp_canal = next(
            (canal["url"] for canal in canales if canal["clave"] == "whatsapp"),
            "",
        )
        context["preguntas_frecuentes"] = PREGUNTAS_FRECUENTES
        context["whatsapp_servicio_url"] = whatsapp_canal
        context["redes_inmediatas"] = [
            canal for canal in canales if canal["clave"] != "cotizador"
        ]
        return context

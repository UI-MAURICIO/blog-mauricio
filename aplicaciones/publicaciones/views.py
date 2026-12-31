from aplicaciones.catalogo.views import DetalleContenidoView, ListaContenidoView

from .models import Publicacion


class ListaPublicacionesView(ListaContenidoView):
    model = Publicacion
    template_name = "catalogo/lista.html"
    context_object_name = "publicaciones"
    extra_context = {
        "eyebrow_seccion": "Journal editorial",
        "titulo_seccion": "Publicaciones",
        "titulo_seo": "Journal de Ingeniería Web y Sistemas | Impulso Digital",
        "descripcion_seccion": "Artículos, guías y análisis sobre ingeniería de sistemas, desarrollo web, diseño de packaging y soluciones digitales para negocios.",
        "descripcion_seo": "Artículos y guías técnicas sobre ingeniería de sistemas, desarrollo web, packaging y soluciones digitales para impulsar la operación de tu negocio.",
        "etiqueta_tarjeta": "Publicación",
    }


class DetallePublicacionView(DetalleContenidoView):
    model = Publicacion
    template_name = "publicaciones/detalle.html"
    context_object_name = "publicacion"
    lista_url_name = "publicaciones:lista"
    seccion = "publicaciones"

    def get_tipo_contenido(self):
        return self.object.get_tipo_display()

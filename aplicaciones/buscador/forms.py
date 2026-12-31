from django import forms

from aplicaciones.catalogo.models import Categoria, Etiqueta
from aplicaciones.publicaciones.models import Publicacion


class BusquedaForm(forms.Form):
    TIPO_OPCIONES = [
        ("", "Todo el contenido"),
        ("producto", "Productos y soluciones"),
        (Publicacion.Tipo.ARTICULO, "Artículos"),
        (Publicacion.Tipo.REVISTA, "Revistas"),
        ("proyecto", "Proyectos"),
        ("servicio", "Servicios"),
    ]

    q = forms.CharField(label="Buscar", required=False, max_length=120)
    categoria = forms.ModelChoiceField(
        label="Categoría",
        queryset=Categoria.objects.order_by("nombre"),
        required=False,
        empty_label="Todas las categorías",
    )
    etiqueta = forms.ModelChoiceField(
        label="Etiqueta",
        queryset=Etiqueta.objects.order_by("nombre"),
        required=False,
        empty_label="Todas las etiquetas",
    )
    tipo = forms.ChoiceField(label="Tipo", choices=TIPO_OPCIONES, required=False)

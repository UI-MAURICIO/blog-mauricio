from django import forms
from django.db.models import Q

from aplicaciones.catalogo.models import Categoria, Etiqueta, Producto, Recurso
from aplicaciones.contacto.models import MensajeContacto
from aplicaciones.proyectos.models import Proyecto
from aplicaciones.publicaciones.models import Publicacion
from aplicaciones.servicios.models import Servicio


class PublicacionForm(forms.ModelForm):
    class Meta:
        model = Publicacion
        fields = (
            "titulo",
            "slug",
            "tipo",
            "numero",
            "resumen",
            "descripcion",
            "estado",
            "fecha_publicacion",
            "categorias",
            "etiquetas",
            "recursos",
        )
        widgets = {
            "resumen": forms.Textarea(attrs={"rows": 3}),
            "descripcion": forms.Textarea(attrs={"rows": 10}),
            "fecha_publicacion": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M",
                attrs={"type": "datetime-local"},
            ),
            "categorias": forms.SelectMultiple(attrs={"size": 6}),
            "etiquetas": forms.SelectMultiple(attrs={"size": 6}),
            "recursos": forms.SelectMultiple(attrs={"size": 8}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["fecha_publicacion"].input_formats = [
            "%Y-%m-%dT%H:%M",
            "%Y-%m-%dT%H:%M:%S",
        ]
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "panel-form-control")
        for field_name in ("titulo", "descripcion", "tipo", "estado"):
            if field_name in self.fields:
                self.fields[field_name].widget.attrs["required"] = "required"


class ProyectoForm(PublicacionForm):
    class Meta(PublicacionForm.Meta):
        model = Proyecto
        fields = (
            "titulo",
            "slug",
            "resumen",
            "descripcion",
            "estado",
            "fecha_publicacion",
            "categorias",
            "etiquetas",
            "recursos",
            "enlace",
            "repositorio",
            "destacado",
        )


class ServicioForm(PublicacionForm):
    class Meta(PublicacionForm.Meta):
        model = Servicio
        fields = (
            "titulo",
            "slug",
            "resumen",
            "descripcion",
            "estado",
            "fecha_publicacion",
            "categorias",
            "etiquetas",
            "recursos",
            "modalidad",
            "precio_desde",
            "costo_mano_obra",
            "modelo_cobro",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in ("precio_desde", "costo_mano_obra", "modelo_cobro"):
            if campo in self.fields:
                self.fields[campo].required = False

    def clean_costo_mano_obra(self):
        return self.cleaned_data.get("costo_mano_obra") or 0

    def clean_modelo_cobro(self):
        return self.cleaned_data.get("modelo_cobro") or Servicio.ModeloCobro.UNICO


class CategoriaForm(forms.ModelForm):
    class Meta:
        model = Categoria
        fields = ("nombre", "slug", "descripcion")


class EtiquetaForm(forms.ModelForm):
    class Meta:
        model = Etiqueta
        fields = ("nombre", "slug")


class RecursoForm(forms.ModelForm):
    class Meta:
        model = Recurso
        fields = ("nombre", "archivo", "texto_alternativo", "publicado", "destacado", "orden")


class ProductoForm(forms.ModelForm):
    class Meta:
        model = Producto
        fields = (
            "nombre",
            "slug",
            "categoria",
            "resumen",
            "descripcion",
            "estilo",
            "imagen",
            "galeria",
            "precio_desde",
            "costo_mano_obra",
            "modelo_cobro",
            "destacado",
            "activo",
            "orden",
        )
        widgets = {
            "resumen": forms.Textarea(attrs={"rows": 3}),
            "descripcion": forms.Textarea(attrs={"rows": 8}),
            "galeria": forms.SelectMultiple(attrs={"size": 8}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        imagenes = Q()
        for extension in (".gif", ".jpeg", ".jpg", ".png", ".webp"):
            imagenes |= Q(archivo__iendswith=extension)
        self.fields["imagen"].queryset = Recurso.objects.filter(imagenes)
        self.fields["galeria"].queryset = Recurso.objects.filter(imagenes)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "panel-form-control")
        for campo in ("costo_mano_obra", "modelo_cobro"):
            if campo in self.fields:
                self.fields[campo].required = False

    def clean_costo_mano_obra(self):
        return self.cleaned_data.get("costo_mano_obra") or 0

    def clean_modelo_cobro(self):
        return self.cleaned_data.get("modelo_cobro") or Producto.ModeloCobro.UNICO


class MensajeContactoEstadoForm(forms.ModelForm):
    class Meta:
        model = MensajeContacto
        fields = ("estado",)
        widgets = {
            "estado": forms.Select(attrs={"class": "panel-form-control"}),
        }

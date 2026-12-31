from django.contrib import admin
from django.db.models import Q

from .models import Categoria, Etiqueta, Producto, Recurso


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "slug")
    search_fields = ("nombre", "descripcion")
    prepopulated_fields = {"slug": ("nombre",)}
    ordering = ("nombre",)


@admin.register(Etiqueta)
class EtiquetaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "slug")
    search_fields = ("nombre",)
    prepopulated_fields = {"slug": ("nombre",)}
    ordering = ("nombre",)


@admin.register(Recurso)
class RecursoAdmin(admin.ModelAdmin):
    list_display = ("nombre", "archivo", "publicado", "destacado", "orden", "subido_por", "creado")
    list_filter = ("publicado", "destacado", "creado")
    list_editable = ("publicado", "destacado", "orden")
    search_fields = ("nombre", "texto_alternativo")
    readonly_fields = ("creado",)
    ordering = ("-creado",)

    def save_model(self, request, obj, form, change):
        if not change and not obj.subido_por_id:
            obj.subido_por = request.user
        super().save_model(request, obj, form, change)


@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = (
        "nombre",
        "categoria",
        "precio_desde",
        "costo_mano_obra",
        "modelo_cobro",
        "estilo",
        "destacado",
        "activo",
        "orden",
    )
    list_filter = ("activo", "destacado", "estilo", "modelo_cobro", "categoria")
    search_fields = ("nombre", "resumen", "descripcion")
    prepopulated_fields = {"slug": ("nombre",)}
    list_editable = ("precio_desde", "costo_mano_obra", "destacado", "activo", "orden")
    filter_horizontal = ("galeria",)
    list_per_page = 20
    readonly_fields = ("creado", "actualizado")

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "imagen":
            kwargs["queryset"] = Recurso.objects.filter(self._filtro_imagenes())
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def formfield_for_manytomany(self, db_field, request, **kwargs):
        if db_field.name == "galeria":
            kwargs["queryset"] = Recurso.objects.filter(self._filtro_imagenes())
        return super().formfield_for_manytomany(db_field, request, **kwargs)

    @staticmethod
    def _filtro_imagenes():
        filtro = Q()
        for extension in (".gif", ".jpeg", ".jpg", ".png", ".webp"):
            filtro |= Q(archivo__iendswith=extension)
        return filtro

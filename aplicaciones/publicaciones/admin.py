from django.contrib import admin

from .models import Publicacion


@admin.register(Publicacion)
class PublicacionAdmin(admin.ModelAdmin):
    change_list_template = (
        "admin/publicaciones/publicacion/change_list.html"
    )
    list_display = ("titulo", "tipo", "estado", "fecha_publicacion", "actualizado")
    list_filter = ("estado", "tipo", "categorias", "etiquetas")
    search_fields = ("titulo", "resumen", "descripcion")
    prepopulated_fields = {"slug": ("titulo",)}
    filter_horizontal = ("categorias", "etiquetas", "recursos")
    date_hierarchy = "creado"
    ordering = ("-creado",)
    list_per_page = 20
    readonly_fields = ("creado", "actualizado")

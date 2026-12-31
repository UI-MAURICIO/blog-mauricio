from django.contrib import admin

from .models import Proyecto


@admin.register(Proyecto)
class ProyectoAdmin(admin.ModelAdmin):
    list_display = ("titulo", "estado", "destacado", "fecha_publicacion", "actualizado")
    list_filter = ("estado", "destacado", "categorias", "etiquetas")
    search_fields = ("titulo", "resumen", "descripcion")
    prepopulated_fields = {"slug": ("titulo",)}
    filter_horizontal = ("categorias", "etiquetas", "recursos")
    date_hierarchy = "creado"
    ordering = ("-creado",)
    list_per_page = 20
    readonly_fields = ("creado", "actualizado")

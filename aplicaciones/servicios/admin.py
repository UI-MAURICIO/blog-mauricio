from django.contrib import admin

from .models import Servicio


@admin.register(Servicio)
class ServicioAdmin(admin.ModelAdmin):
    list_display = (
        "titulo",
        "modalidad",
        "precio_desde",
        "costo_mano_obra",
        "modelo_cobro",
        "estado",
        "fecha_publicacion",
    )
    list_filter = ("estado", "modalidad", "modelo_cobro", "categorias", "etiquetas")
    list_editable = ("precio_desde", "costo_mano_obra")
    search_fields = ("titulo", "resumen", "descripcion")
    prepopulated_fields = {"slug": ("titulo",)}
    filter_horizontal = ("categorias", "etiquetas", "recursos")
    date_hierarchy = "creado"
    ordering = ("-creado",)
    list_per_page = 20
    readonly_fields = ("creado", "actualizado")

from django.contrib import admin

from .models import (
    ConfiguracionRedes,
    ItemPresupuesto,
    MensajeContacto,
    Presupuesto,
    RespuestaMensaje,
)


class RespuestaMensajeInline(admin.TabularInline):
    model = RespuestaMensaje
    extra = 0
    readonly_fields = ("autor", "origen", "canal_entrega", "enviado_por_correo", "creado")
    fields = ("origen", "autor", "canal_entrega", "cuerpo", "enviado_por_correo", "creado")


class ItemPresupuestoInline(admin.TabularInline):
    model = ItemPresupuesto
    extra = 0
    readonly_fields = ("tipo", "nombre", "cantidad", "precio_unitario", "mano_obra_unitaria", "subtotal")


@admin.register(MensajeContacto)
class MensajeContactoAdmin(admin.ModelAdmin):
    inlines = (RespuestaMensajeInline,)
    list_display = (
        "asunto",
        "nombre",
        "correo",
        "canal_preferido",
        "producto",
        "estado",
        "recibido",
    )
    list_filter = ("estado", "canal_preferido", "recibido")
    search_fields = ("nombre", "correo", "telefono_whatsapp", "asunto", "mensaje")
    ordering = ("-recibido",)
    list_per_page = 25
    readonly_fields = ("nombre", "correo", "asunto", "mensaje", "recibido", "actualizado")


@admin.register(Presupuesto)
class PresupuestoAdmin(admin.ModelAdmin):
    inlines = (ItemPresupuestoInline,)
    list_display = (
        "folio",
        "empresa_negocio",
        "modelo_negocio",
        "subtotal_productos",
        "subtotal_servicios",
        "total_mano_obra",
        "total_estimado",
        "creado",
    )
    list_filter = ("modelo_negocio", "estado_material", "complejidad", "urgencia", "creado")
    search_fields = ("empresa_negocio", "sector_industria", "objetivo_principal", "solicitud__nombre", "solicitud__correo")
    readonly_fields = (
        "token",
        "subtotal_productos",
        "subtotal_servicios",
        "costo_contenido",
        "mano_obra_base",
        "recargo_urgencia",
        "total_mano_obra",
        "total_estimado",
        "anticipo_sugerido",
        "creado",
        "actualizado",
    )


@admin.register(ConfiguracionRedes)
class ConfiguracionRedesAdmin(admin.ModelAdmin):
    list_display = (
        "__str__",
        "whatsapp_numero",
        "instagram",
        "telegram",
        "facebook",
        "tiktok",
        "actualizado",
    )

    def has_add_permission(self, request):
        return not ConfiguracionRedes.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

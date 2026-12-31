from django.contrib import admin

from .models import ConfiguracionPago, Pago


@admin.register(ConfiguracionPago)
class ConfiguracionPagoAdmin(admin.ModelAdmin):
    list_display = (
        "__str__",
        "stripe_activo",
        "paypal_activo",
        "zelle_activo",
        "binance_activo",
        "pago_movil_activo",
        "transferencia_activo",
        "ubii_activo",
        "modo_sandbox",
        "tasa_cambio_ves",
        "actualizado",
    )

    def has_add_permission(self, request):
        return not ConfiguracionPago.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Pago)
class PagoAdmin(admin.ModelAdmin):
    list_display = (
        "codigo",
        "presupuesto",
        "metodo",
        "modalidad",
        "monto_usd",
        "estado",
        "es_sandbox",
        "referencia_externa",
        "creado",
    )
    list_filter = ("estado", "metodo", "modalidad", "es_sandbox", "creado")
    search_fields = ("referencia_externa", "titular_origen", "presupuesto__empresa_negocio")
    readonly_fields = ("token", "creado", "actualizado", "verificado_en")

from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Q, Sum
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.generic import DetailView, ListView, UpdateView

from aplicaciones.pagos.forms import ConfiguracionPagoForm, RevisionPagoForm
from aplicaciones.pagos.models import ConfiguracionPago, Pago
from aplicaciones.pagos.pasarelas import (
    confirmar_pago_aprobado,
    notificar_estado_pago_correo,
    paypal_credenciales_listas,
    registrar_evento_pago_en_hilo,
    resumir_estado_pagos_presupuesto,
    stripe_credenciales_listas,
)
from aplicaciones.usuarios.permisos import administrador_panel_requerido

from .views import PanelContextMixin


@method_decorator(administrador_panel_requerido, name="dispatch")
class PagosListaPanelView(PanelContextMixin, PermissionRequiredMixin, ListView):
    model = Pago
    template_name = "panel/pagos/lista.html"
    context_object_name = "pagos"
    paginate_by = 20
    permission_required = "pagos.view_pago"
    raise_exception = True

    def get_queryset(self):
        qs = Pago.objects.select_related(
            "presupuesto", "presupuesto__solicitud", "cliente", "verificado_por"
        )
        estado = self.request.GET.get("estado", "").strip()
        metodo = self.request.GET.get("metodo", "").strip()
        q = self.request.GET.get("q", "").strip()
        if estado in dict(Pago.Estado.choices):
            qs = qs.filter(estado=estado)
        if metodo in dict(Pago.Metodo.choices):
            qs = qs.filter(metodo=metodo)
        if q:
            qs = qs.filter(
                Q(referencia_externa__icontains=q)
                | Q(titular_origen__icontains=q)
                | Q(presupuesto__empresa_negocio__icontains=q)
                | Q(presupuesto__solicitud__nombre__icontains=q)
                | Q(presupuesto__solicitud__correo__icontains=q)
            )
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filtro_estado"] = self.request.GET.get("estado", "").strip()
        context["filtro_metodo"] = self.request.GET.get("metodo", "").strip()
        context["busqueda"] = self.request.GET.get("q", "").strip()
        context["estados_pago"] = Pago.Estado.choices
        context["metodos_pago"] = Pago.Metodo.choices
        context["total_aprobado_usd"] = (
            Pago.objects.filter(estado=Pago.Estado.APROBADO).aggregate(
                total=Sum("monto_usd")
            )["total"]
            or Decimal("0.00")
        )
        context["total_en_revision_usd"] = (
            Pago.objects.filter(estado=Pago.Estado.EN_REVISION).aggregate(
                total=Sum("monto_usd")
            )["total"]
            or Decimal("0.00")
        )
        context["cantidad_en_revision"] = Pago.objects.filter(
            estado=Pago.Estado.EN_REVISION
        ).count()
        context["config_pago"] = ConfiguracionPago.obtener()
        context["stripe_live"] = stripe_credenciales_listas()
        context["paypal_live"] = paypal_credenciales_listas()
        return context


@method_decorator(administrador_panel_requerido, name="dispatch")
class PagoDetallePanelView(PanelContextMixin, PermissionRequiredMixin, DetailView):
    model = Pago
    template_name = "panel/pagos/detalle.html"
    context_object_name = "pago"
    permission_required = "pagos.view_pago"
    raise_exception = True

    def get_queryset(self):
        return Pago.objects.select_related(
            "presupuesto", "presupuesto__solicitud", "cliente", "verificado_por"
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["resumen_presupuesto"] = resumir_estado_pagos_presupuesto(
            self.object.presupuesto
        )
        context["revision_form"] = RevisionPagoForm(
            initial={"notas_internas": self.object.notas_internas}
        )
        return context

    def post(self, request, *args, **kwargs):
        if not request.user.has_perm("pagos.change_pago"):
            raise PermissionDenied("No tienes permiso para conciliar o modificar pagos.")
        self.object = self.get_object()
        form = RevisionPagoForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Selecciona una acción válida de conciliación.")
            return redirect("panel:pago_detalle", pk=self.object.pk)

        accion = form.cleaned_data["accion"]
        nota = form.cleaned_data.get("notas_internas", "").strip()

        if accion == "aprobar":
            confirmar_pago_aprobado(
                self.object,
                verificado_por=request.user,
                nota=nota or "Aprobado manualmente desde el panel de control.",
                request=request,
            )
            messages.success(
                request,
                f"Pago {self.object.codigo} aprobado y notificado al cliente.",
            )
        elif accion == "rechazar":
            self.object.estado = Pago.Estado.RECHAZADO
            self.object.verificado_por = request.user
            self.object.verificado_en = timezone.now()
            self.object.notas_internas = nota or "Comprobante rechazado en conciliación."
            self.object.save(
                update_fields=[
                    "estado",
                    "verificado_por",
                    "verificado_en",
                    "notas_internas",
                    "actualizado",
                ]
            )
            registrar_evento_pago_en_hilo(
                self.object,
                (
                    f"Pago {self.object.codigo} marcado como rechazado: "
                    f"{self.object.notas_internas}. Puedes volver a reportar tu comprobante desde el enlace del presupuesto."
                ),
            )
            notificar_estado_pago_correo(self.object, request=request)
            messages.warning(request, f"Pago {self.object.codigo} marcado como rechazado.")
        elif accion == "reembolsar":
            self.object.estado = Pago.Estado.REEMBOLSADO
            self.object.verificado_por = request.user
            self.object.verificado_en = timezone.now()
            self.object.notas_internas = nota or "Pago marcado como reembolsado."
            self.object.save(
                update_fields=[
                    "estado",
                    "verificado_por",
                    "verificado_en",
                    "notas_internas",
                    "actualizado",
                ]
            )
            messages.info(request, f"Pago {self.object.codigo} actualizado a reembolsado.")

        return redirect("panel:pago_detalle", pk=self.object.pk)


@method_decorator(administrador_panel_requerido, name="dispatch")
class ConfiguracionPagoPanelView(PanelContextMixin, PermissionRequiredMixin, UpdateView):
    model = ConfiguracionPago
    form_class = ConfiguracionPagoForm
    template_name = "panel/pagos/configuracion.html"
    success_url = reverse_lazy("panel:pagos_configuracion")
    permission_required = "pagos.change_configuracionpago"
    raise_exception = True

    def get_object(self, queryset=None):
        return ConfiguracionPago.obtener()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["stripe_live"] = stripe_credenciales_listas()
        context["paypal_live"] = paypal_credenciales_listas()
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(
            self.request,
            "Configuración de la pasarela híbrida y cuentas receptoras actualizada.",
        )
        return response

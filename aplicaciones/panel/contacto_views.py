import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.core.exceptions import PermissionDenied
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views import View
from django.views.generic import DeleteView, DetailView, ListView, TemplateView, UpdateView

from aplicaciones.catalogo.agente_faq import diagnosticar_agentes_sistema
from aplicaciones.contacto.alertas import enviar_alerta_movil, estado_canales_alerta

from aplicaciones.contacto.canales import (
    construir_url_red_social,
    notificar_respuesta_equipo,
    serializar_respuesta,
    url_whatsapp_hacia_cliente,
)
from aplicaciones.contacto.forms import ConfiguracionRedesForm, RespuestaMensajeForm
from aplicaciones.contacto.models import ConfiguracionRedes, MensajeContacto, RespuestaMensaje

from .forms import MensajeContactoEstadoForm
from .views import PanelContextMixin, administrador_panel_requerido


@method_decorator(administrador_panel_requerido, name="dispatch")
class MensajesContactoListaView(PanelContextMixin, PermissionRequiredMixin, ListView):
    model = MensajeContacto
    context_object_name = "mensajes_contacto"
    template_name = "panel/contacto/lista.html"
    paginate_by = 20
    permission_required = "contacto.view_mensajecontacto"
    raise_exception = True

    def get_queryset(self):
        queryset = (
            MensajeContacto.objects.select_related("producto", "cliente")
            .annotate(total_respuestas=Count("respuestas"))
        )
        consulta = self.request.GET.get("q", "").strip()[:120]
        estado = self.request.GET.get("estado", "")
        canal = self.request.GET.get("canal", "")
        if consulta:
            queryset = queryset.filter(
                Q(nombre__icontains=consulta)
                | Q(correo__icontains=consulta)
                | Q(telefono_whatsapp__icontains=consulta)
                | Q(asunto__icontains=consulta)
                | Q(mensaje__icontains=consulta)
            )
        if estado in MensajeContacto.Estado.values:
            queryset = queryset.filter(estado=estado)
        if canal in MensajeContacto.CanalPreferido.values:
            queryset = queryset.filter(canal_preferido=canal)
        if self.request.GET.get("orden") == "antiguos":
            return queryset.order_by("recibido")
        return queryset.order_by("-recibido")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filtros"] = self.request.GET
        context["estados"] = MensajeContacto.Estado.choices
        context["canales"] = MensajeContacto.CanalPreferido.choices
        return context


@method_decorator(administrador_panel_requerido, name="dispatch")
class MensajeContactoDetalleView(PanelContextMixin, PermissionRequiredMixin, DetailView):
    model = MensajeContacto
    context_object_name = "mensaje_contacto"
    template_name = "panel/contacto/detalle.html"
    permission_required = "contacto.view_mensajecontacto"
    raise_exception = True

    def get_queryset(self):
        return (
            MensajeContacto.objects.select_related("producto", "cliente", "presupuesto")
            .prefetch_related("respuestas__autor")
        )

    def get_context_data(self, **kwargs):
        self.object.respuestas.filter(
            origen=RespuestaMensaje.Origen.CLIENTE,
            leido_en__isnull=True,
        ).update(leido_en=timezone.now())
        context = super().get_context_data(**kwargs)
        context["respuesta_form"] = RespuestaMensajeForm(
            es_equipo=True,
            initial={"canal_entrega": self.object.canal_preferido},
        )
        context["whatsapp_cliente_url"] = url_whatsapp_hacia_cliente(self.object)
        context["red_social_url"] = construir_url_red_social(self.object.red_social)
        return context


@method_decorator(administrador_panel_requerido, name="dispatch")
class MensajeContactoResponderView(PanelContextMixin, PermissionRequiredMixin, View):
    permission_required = "contacto.change_mensajecontacto"
    raise_exception = True

    def post(self, request, pk):
        solicitud = get_object_or_404(MensajeContacto, pk=pk)
        form = RespuestaMensajeForm(request.POST, es_equipo=True)
        if form.is_valid():
            with transaction.atomic():
                respuesta = form.save(commit=False)
                respuesta.solicitud = solicitud
                respuesta.autor = request.user
                respuesta.origen = RespuestaMensaje.Origen.EQUIPO
                respuesta.save()
                solicitud.estado = MensajeContacto.Estado.RESPONDIDO
                solicitud.save(update_fields=["estado", "actualizado"])
            if form.cleaned_data.get("enviar_correo"):
                notificar_respuesta_equipo(solicitud, respuesta)
            messages.success(request, "La respuesta se registró en el hilo de la solicitud.")
        else:
            messages.error(request, "Escribe un mensaje válido para responder.")
        return redirect("panel:mensaje_contacto_detalle", pk=solicitud.pk)


@method_decorator(administrador_panel_requerido, name="dispatch")
class MensajeContactoApiView(PermissionRequiredMixin, View):
    """API JSON en tiempo real para el hilo de atención del equipo."""

    permission_required = "contacto.view_mensajecontacto"
    raise_exception = True

    def get(self, request, pk):
        solicitud = get_object_or_404(MensajeContacto, pk=pk)
        solicitud.respuestas.filter(
            origen=RespuestaMensaje.Origen.CLIENTE,
            leido_en__isnull=True,
        ).update(leido_en=timezone.now())
        try:
            after_id = max(0, int(request.GET.get("after", "0")))
        except (TypeError, ValueError):
            after_id = 0
        respuestas = (
            solicitud.respuestas.select_related("autor")
            .filter(pk__gt=after_id)
            .order_by("pk")
        )
        leidos_ids = list(
            solicitud.respuestas.filter(
                origen=RespuestaMensaje.Origen.EQUIPO,
                leido_en__isnull=False,
            ).values_list("pk", flat=True)
        )
        return JsonResponse(
            {
                "solicitud_id": solicitud.pk,
                "estado": solicitud.estado,
                "estado_label": solicitud.get_estado_display(),
                "total_respuestas": solicitud.respuestas.count(),
                "leidos_ids": leidos_ids,
                "mensajes": [serializar_respuesta(r) for r in respuestas],
            }
        )

    def post(self, request, pk):
        if not request.user.has_perm("contacto.change_mensajecontacto"):
            raise PermissionDenied("No tienes permiso para responder mensajes.")
        solicitud = get_object_or_404(MensajeContacto, pk=pk)
        if request.content_type and "application/json" in request.content_type:
            try:
                datos = json.loads(request.body or "{}")
            except (json.JSONDecodeError, UnicodeDecodeError):
                return JsonResponse({"error": "Formato JSON inválido."}, status=400)
            if not isinstance(datos, dict):
                return JsonResponse({"error": "Solicitud inválida."}, status=400)
            cuerpo = str(datos.get("cuerpo", "")).strip()
            canal = str(datos.get("canal_entrega", solicitud.canal_preferido)).strip()
            raw_correo = datos.get("enviar_correo", True)
            if isinstance(raw_correo, str):
                enviar_correo = raw_correo.strip().lower() in {"1", "true", "yes", "on"}
            else:
                enviar_correo = bool(raw_correo)
        else:
            cuerpo = request.POST.get("cuerpo", "").strip()
            canal = request.POST.get("canal_entrega", solicitud.canal_preferido).strip()
            enviar_correo = request.POST.get("enviar_correo") in {"on", "true", "1", True}

        if not cuerpo:
            return JsonResponse({"error": "Escribe una respuesta antes de enviar."}, status=400)
        if len(cuerpo) > 5000:
            return JsonResponse({"error": "La respuesta supera el máximo de 5000 caracteres."}, status=400)
        if canal not in MensajeContacto.CanalPreferido.values:
            canal = MensajeContacto.CanalPreferido.PLATAFORMA

        with transaction.atomic():
            respuesta = RespuestaMensaje.objects.create(
                solicitud=solicitud,
                autor=request.user,
                origen=RespuestaMensaje.Origen.EQUIPO,
                canal_entrega=canal,
                cuerpo=cuerpo,
            )
            solicitud.estado = MensajeContacto.Estado.RESPONDIDO
            solicitud.save(update_fields=["estado", "actualizado"])
        if enviar_correo:
            notificar_respuesta_equipo(solicitud, respuesta)

        return JsonResponse(
            {
                "ok": True,
                "estado": solicitud.estado,
                "estado_label": solicitud.get_estado_display(),
                "total_respuestas": solicitud.respuestas.count(),
                "mensaje": serializar_respuesta(respuesta),
            },
            status=201,
        )


@method_decorator(administrador_panel_requerido, name="dispatch")
class MensajeContactoEstadoView(PanelContextMixin, PermissionRequiredMixin, UpdateView):
    model = MensajeContacto
    form_class = MensajeContactoEstadoForm
    context_object_name = "mensaje_contacto"
    template_name = "panel/contacto/estado.html"
    permission_required = "contacto.change_mensajecontacto"
    raise_exception = True

    def get_success_url(self):
        return reverse("panel:mensaje_contacto_detalle", kwargs={"pk": self.object.pk})

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "El estado del mensaje se actualizó.")
        return response


@method_decorator(administrador_panel_requerido, name="dispatch")
class MensajeContactoEliminarView(PanelContextMixin, PermissionRequiredMixin, DeleteView):
    model = MensajeContacto
    context_object_name = "mensaje_contacto"
    template_name = "panel/contacto/confirmar_eliminacion.html"
    permission_required = "contacto.delete_mensajecontacto"
    raise_exception = True
    success_url = reverse_lazy("panel:mensajes_contacto")

    def form_valid(self, form):
        messages.success(self.request, "El mensaje se eliminó.")
        return super().form_valid(form)


@method_decorator(administrador_panel_requerido, name="dispatch")
class PanelNotificacionesView(PanelContextMixin, PermissionRequiredMixin, TemplateView):
    """Centro de diagnóstico y prueba de alertas al teléfono, WhatsApp y correo SMTP."""

    template_name = "panel/contacto/notificaciones.html"
    permission_required = "contacto.view_mensajecontacto"
    raise_exception = True

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["agentes_sistema"] = diagnosticar_agentes_sistema()
        context["canales_alerta"] = estado_canales_alerta()
        context["email_destino"] = getattr(settings, "CONTACTO_NOTIFICACION_EMAIL", "")
        context["email_host"] = getattr(settings, "EMAIL_HOST", "")
        context["whatsapp_numero"] = getattr(settings, "STUDIO_WHATSAPP_NUMBER", "")
        context["redes_form"] = kwargs.get(
            "redes_form",
            ConfiguracionRedesForm(instance=ConfiguracionRedes.obtener()),
        )
        return context

    def post(self, request, *args, **kwargs):
        if request.POST.get("accion") == "guardar_redes":
            if not request.user.has_perm("contacto.change_configuracionredes"):
                raise PermissionDenied("No tienes permiso para modificar las redes sociales.")
            cfg = ConfiguracionRedes.obtener()
            form = ConfiguracionRedesForm(request.POST, instance=cfg)
            if form.is_valid():
                form.save()
                messages.success(
                    request,
                    "Redes sociales y canales públicos actualizados en todo el sitio.",
                )
                return redirect("panel:notificaciones_movil")
            return self.render_to_response(self.get_context_data(redes_form=form))

        ruta = reverse("panel:mensajes_contacto")
        base_canonica = getattr(settings, "SITE_CANONICAL_URL", "").strip().rstrip("/")
        host = request.get_host().split(":")[0]
        if base_canonica and host in {"127.0.0.1", "localhost"}:
            enlace = f"{base_canonica}{ruta}"
        else:
            enlace = request.build_absolute_uri(ruta)
        resultados = enviar_alerta_movil(
            "prueba_sistema",
            "Prueba de alerta · Impulso Digital",
            (
                "Esta es una alerta de prueba enviada desde tu Panel de Control. "
                "Tus avisos de nuevos mensajes, presupuestos y pagos están conectados."
            ),
            enlace=enlace,
            metadatos={"usuario": request.user.username},
        )
        correo_ok = False
        destino = getattr(settings, "CONTACTO_NOTIFICACION_EMAIL", "").strip()
        if destino:
            try:
                correo_ok = bool(
                    send_mail(
                        "[Impulso Digital] Prueba de correo SMTP y alertas",
                        (
                            "Tu bandeja de correo está conectada correctamente para recibir "
                            f"avisos de nuevos mensajes, presupuestos y pagos.\n\nPanel: {enlace}\n"
                        ),
                        settings.DEFAULT_FROM_EMAIL,
                        [destino],
                        fail_silently=True,
                    )
                )
            except Exception:
                correo_ok = False

        activos = [k for k, ok in resultados.items() if ok]
        if correo_ok:
            activos.append("correo")

        if activos:
            messages.success(
                request,
                f"Alerta de prueba enviada correctamente por: {', '.join(activos)}.",
            )
        else:
            messages.warning(
                request,
                "Ningún canal externo respondió todavía. Agrega al menos una clave (CallMeBot, Telegram, ntfy, WhatsApp Cloud o SMTP) en tu archivo .env.",
            )
        return redirect("panel:notificaciones_movil")

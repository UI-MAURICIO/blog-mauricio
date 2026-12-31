import json

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.views import LoginView, LogoutView
from django.db import transaction
from django.db.models import Count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views import View
from django.views.generic import DetailView, FormView, ListView, TemplateView, UpdateView

from aplicaciones.catalogo.models import Producto
from aplicaciones.contacto.canales import (
    construir_url_red_social,
    notificar_mensaje_cliente,
    notificar_nueva_solicitud,
    serializar_respuesta,
    url_whatsapp_hacia_estudio,
)
from aplicaciones.contacto.forms import NuevaConsultaClienteForm, RespuestaMensajeForm
from aplicaciones.contacto.models import MensajeContacto, RespuestaMensaje

from .forms import LoginClienteForm, PerfilClienteForm, RegistroClienteForm
from .models import PerfilUsuario
from .permisos import cliente_requerido, es_administrador_panel, es_cliente


def _queryset_solicitudes_cliente(usuario):
    return (
        MensajeContacto.objects.filter(cliente=usuario)
        .select_related("producto")
        .annotate(total_respuestas=Count("respuestas"))
        .order_by("-actualizado", "-recibido")
    )


class RegistroClienteView(FormView):
    template_name = "usuarios/registro.html"
    form_class = RegistroClienteForm
    success_url = reverse_lazy("usuarios:espacio")

    def dispatch(self, request, *args, **kwargs):
        if es_administrador_panel(request.user):
            return redirect("panel:inicio")
        if es_cliente(request.user):
            return redirect("usuarios:espacio")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        usuario = form.save()
        login(
            self.request,
            usuario,
            backend="django.contrib.auth.backends.ModelBackend",
        )
        messages.success(
            self.request,
            "Tu cuenta de cliente se creó correctamente. Ya puedes gestionar tus consultas y canales.",
        )
        return super().form_valid(form)


class LoginClienteView(LoginView):
    template_name = "usuarios/login.html"
    authentication_form = LoginClienteForm

    def dispatch(self, request, *args, **kwargs):
        if es_administrador_panel(request.user):
            return redirect("panel:inicio")
        if es_cliente(request.user):
            return redirect("usuarios:espacio")
        return super().dispatch(request, *args, **kwargs)

    def get_success_url(self):
        redirect_to = self.get_redirect_url()
        if redirect_to:
            return redirect_to
        if es_administrador_panel(self.request.user):
            return str(reverse_lazy("panel:inicio"))
        return str(reverse_lazy("usuarios:espacio"))


class LogoutClienteView(LogoutView):
    next_page = "inicio:principal"


@method_decorator(cliente_requerido, name="dispatch")
class EspacioClienteView(TemplateView):
    template_name = "usuarios/espacio.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        perfil, _ = PerfilUsuario.objects.get_or_create(
            usuario=self.request.user,
            defaults={"rol": PerfilUsuario.Rol.CLIENTE},
        )
        context["perfil"] = perfil
        context["mensajes_enviados"] = _queryset_solicitudes_cliente(self.request.user)[:10]
        from aplicaciones.contacto.models import Presupuesto
        from aplicaciones.pagos.models import Pago
        from aplicaciones.pagos.pasarelas import resumir_estado_pagos_presupuesto

        presupuestos = list(
            Presupuesto.objects.filter(cliente=self.request.user)
            .prefetch_related("pagos")
            .order_by("-creado")[:8]
        )
        context["presupuestos_cliente"] = [
            {"presupuesto": p, "resumen": resumir_estado_pagos_presupuesto(p)}
            for p in presupuestos
        ]
        context["pagos_recientes"] = list(
            Pago.objects.filter(cliente=self.request.user)
            .select_related("presupuesto")
            .order_by("-creado")[:6]
        )
        return context


@method_decorator(cliente_requerido, name="dispatch")
class PerfilClienteView(UpdateView):
    template_name = "usuarios/perfil.html"
    form_class = PerfilClienteForm
    success_url = reverse_lazy("usuarios:espacio")

    def get_object(self, queryset=None):
        perfil, _ = PerfilUsuario.objects.get_or_create(
            usuario=self.request.user,
            defaults={"rol": PerfilUsuario.Rol.CLIENTE},
        )
        return perfil

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Tus datos y canales de contacto se actualizaron.")
        return response


@method_decorator(cliente_requerido, name="dispatch")
class MensajesClienteListaView(ListView):
    template_name = "usuarios/mensajes_lista.html"
    context_object_name = "solicitudes"
    paginate_by = 15

    def get_queryset(self):
        return _queryset_solicitudes_cliente(self.request.user)


@method_decorator(cliente_requerido, name="dispatch")
class MensajeClienteCrearView(FormView):
    template_name = "usuarios/mensaje_nuevo.html"
    form_class = NuevaConsultaClienteForm

    def get_initial(self):
        inicial = super().get_initial()
        perfil, _ = PerfilUsuario.objects.get_or_create(
            usuario=self.request.user,
            defaults={"rol": PerfilUsuario.Rol.CLIENTE},
        )
        inicial["telefono_whatsapp"] = perfil.telefono_whatsapp
        inicial["red_social"] = perfil.red_social
        inicial["canal_preferido"] = perfil.canal_preferido
        producto_slug = self.request.GET.get("producto", "").strip()[:120]
        if producto_slug:
            producto = Producto.objects.filter(slug=producto_slug, activo=True).first()
            if producto:
                inicial["producto"] = producto.pk
                inicial["asunto"] = f"Consulta sobre {producto.nombre}"
        return inicial

    def form_valid(self, form):
        solicitud = form.save(commit=False)
        solicitud.cliente = self.request.user
        solicitud.nombre = (
            self.request.user.get_full_name().strip() or self.request.user.username
        )
        solicitud.correo = self.request.user.email or f"{self.request.user.username}@cliente.local"
        solicitud.save()
        notificar_nueva_solicitud(solicitud)
        messages.success(
            self.request,
            "Tu consulta quedó registrada en la plataforma de mensajería.",
        )
        return redirect("usuarios:mensaje_detalle", pk=solicitud.pk)


@method_decorator(cliente_requerido, name="dispatch")
class MensajeClienteDetalleView(DetailView):
    template_name = "usuarios/mensaje_detalle.html"
    context_object_name = "solicitud"

    def get_queryset(self):
        return _queryset_solicitudes_cliente(self.request.user).prefetch_related(
            "respuestas__autor"
        )

    def get_context_data(self, **kwargs):
        self.object.respuestas.filter(
            origen=RespuestaMensaje.Origen.EQUIPO,
            leido_en__isnull=True,
        ).update(leido_en=timezone.now())
        context = super().get_context_data(**kwargs)
        context["respuesta_form"] = kwargs.get(
            "respuesta_form",
            RespuestaMensajeForm(es_equipo=False),
        )
        context["whatsapp_estudio_url"] = url_whatsapp_hacia_estudio(self.object)
        context["red_social_url"] = construir_url_red_social(self.object.red_social)
        return context

    def post(self, request, *args, **kwargs):
        self.object = get_object_or_404(self.get_queryset(), pk=kwargs["pk"])
        form = RespuestaMensajeForm(request.POST, es_equipo=False)
        if form.is_valid():
            with transaction.atomic():
                respuesta = form.save(commit=False)
                respuesta.solicitud = self.object
                respuesta.autor = request.user
                respuesta.origen = RespuestaMensaje.Origen.CLIENTE
                respuesta.canal_entrega = MensajeContacto.CanalPreferido.PLATAFORMA
                respuesta.save()
                if self.object.estado != MensajeContacto.Estado.NUEVO:
                    self.object.estado = MensajeContacto.Estado.NUEVO
                    self.object.save(update_fields=["estado", "actualizado"])
                else:
                    self.object.save(update_fields=["actualizado"])
            notificar_mensaje_cliente(self.object, respuesta)
            messages.success(request, "Tu mensaje fue enviado al equipo.")
            return redirect(reverse("usuarios:mensaje_detalle", kwargs={"pk": self.object.pk}))
        return self.render_to_response(self.get_context_data(respuesta_form=form))


@method_decorator(cliente_requerido, name="dispatch")
class MensajeClienteApiView(View):
    """API JSON en tiempo real para sincronizar y enviar mensajes del cliente."""

    def _obtener_solicitud(self, request, pk):
        return get_object_or_404(_queryset_solicitudes_cliente(request.user), pk=pk)

    def get(self, request, pk):
        solicitud = self._obtener_solicitud(request, pk)
        solicitud.respuestas.filter(
            origen=RespuestaMensaje.Origen.EQUIPO,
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
                origen=RespuestaMensaje.Origen.CLIENTE,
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
        solicitud = self._obtener_solicitud(request, pk)
        if request.content_type and "application/json" in request.content_type:
            try:
                datos = json.loads(request.body or "{}")
            except (json.JSONDecodeError, UnicodeDecodeError):
                return JsonResponse({"error": "Formato JSON inválido."}, status=400)
            if not isinstance(datos, dict):
                return JsonResponse({"error": "Solicitud inválida."}, status=400)
            cuerpo = str(datos.get("cuerpo", "")).strip()
        else:
            cuerpo = request.POST.get("cuerpo", "").strip()

        if not cuerpo:
            return JsonResponse({"error": "Escribe un mensaje antes de enviar."}, status=400)
        if len(cuerpo) > 5000:
            return JsonResponse({"error": "El mensaje supera el máximo de 5000 caracteres."}, status=400)

        with transaction.atomic():
            respuesta = RespuestaMensaje.objects.create(
                solicitud=solicitud,
                autor=request.user,
                origen=RespuestaMensaje.Origen.CLIENTE,
                canal_entrega=MensajeContacto.CanalPreferido.PLATAFORMA,
                cuerpo=cuerpo,
            )
            if solicitud.estado != MensajeContacto.Estado.NUEVO:
                solicitud.estado = MensajeContacto.Estado.NUEVO
                solicitud.save(update_fields=["estado", "actualizado"])
            else:
                solicitud.save(update_fields=["actualizado"])

        notificar_mensaje_cliente(solicitud, respuesta)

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

from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import LoginView, LogoutView
from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from django.shortcuts import redirect
from django.utils.decorators import method_decorator
from django.views.generic import TemplateView

from aplicaciones.catalogo.models import (
    Categoria,
    EstadoContenido,
    Etiqueta,
    Producto,
    Recurso,
)
from aplicaciones.contacto.models import MensajeContacto
from aplicaciones.pagos.models import Pago
from aplicaciones.proyectos.models import Proyecto
from aplicaciones.publicaciones.models import Publicacion
from aplicaciones.servicios.models import Servicio
from aplicaciones.usuarios.permisos import (
    administrador_panel_requerido,
    es_administrador_panel,
    obtener_etiqueta_rol,
)


class PanelContextMixin:
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        usuario = self.request.user
        puede_ver_contacto = usuario.has_perm("contacto.view_mensajecontacto")
        context["panel_mensajes_pendientes"] = (
            MensajeContacto.objects.filter(estado=MensajeContacto.Estado.NUEVO).count()
            if puede_ver_contacto
            else 0
        )
        context["panel_pagos_pendientes"] = (
            Pago.objects.filter(estado=Pago.Estado.EN_REVISION).count()
            if usuario.has_perm("pagos.view_pago")
            else 0
        )
        context["panel_es_root"] = bool(usuario.is_superuser)
        context["panel_rol_etiqueta"] = obtener_etiqueta_rol(usuario)
        return context


class FormularioAccesoPanel(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Usuario"
        self.fields["username"].widget.attrs.update(
            {
                "class": "panel-login-input",
                "autocomplete": "username",
                "autocapitalize": "none",
                "spellcheck": "false",
                "placeholder": "Tu nombre de usuario",
            }
        )
        self.fields["password"].label = "Contraseña"
        self.fields["password"].widget.attrs.update(
            {
                "class": "panel-login-input",
                "autocomplete": "current-password",
                "placeholder": "Tu contraseña",
            }
        )

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not (user.is_superuser or user.is_staff):
            raise ValidationError(
                "Esta cuenta no tiene acceso al panel de administración.",
                code="not_panel_admin",
            )


class PanelLoginView(LoginView):
    template_name = "panel/login.html"
    authentication_form = FormularioAccesoPanel
    next_page = "panel:inicio"

    def dispatch(self, request, *args, **kwargs):
        if es_administrador_panel(request.user):
            return redirect("panel:inicio")
        return super().dispatch(request, *args, **kwargs)


class PanelLogoutView(LogoutView):
    next_page = "panel:login"


@method_decorator(administrador_panel_requerido, name="dispatch")
class PanelInicioView(PanelContextMixin, TemplateView):
    template_name = "panel/inicio.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        usuario = self.request.user
        pub_stats = Publicacion.objects.aggregate(
            total=Count("pk"),
            borradores=Count("pk", filter=Q(estado=EstadoContenido.BORRADOR)),
        )
        proy_stats = Proyecto.objects.aggregate(
            total=Count("pk"),
            borradores=Count("pk", filter=Q(estado=EstadoContenido.BORRADOR)),
        )
        serv_stats = Servicio.objects.aggregate(
            total=Count("pk"),
            borradores=Count("pk", filter=Q(estado=EstadoContenido.BORRADOR)),
        )
        prod_stats = Producto.objects.aggregate(
            total=Count("pk"),
            activos=Count("pk", filter=Q(activo=True)),
        )
        rec_stats = Recurso.objects.aggregate(
            total=Count("pk"),
            publicados=Count("pk", filter=Q(publicado=True)),
        )
        context["resumen"] = {
            "publicaciones": pub_stats["total"],
            "proyectos": proy_stats["total"],
            "servicios": serv_stats["total"],
            "productos": prod_stats["total"],
            "productos_activos": prod_stats["activos"],
            "mensajes": context["panel_mensajes_pendientes"],
            "categorias": Categoria.objects.count(),
            "etiquetas": Etiqueta.objects.count(),
            "recursos": rec_stats["total"],
            "recursos_publicados": rec_stats["publicados"],
            "usuarios": get_user_model().objects.count() if usuario.is_superuser else 0,
            "borradores": (
                pub_stats["borradores"]
                + proy_stats["borradores"]
                + serv_stats["borradores"]
            ),
        }
        valores_grafico = [
            ("Publicaciones", context["resumen"]["publicaciones"]),
            ("Proyectos", context["resumen"]["proyectos"]),
            ("Servicios", context["resumen"]["servicios"]),
            ("Productos", context["resumen"]["productos"]),
        ]
        maximo_grafico = max((valor for _, valor in valores_grafico), default=0)
        context["distribucion_contenido"] = [
            {
                "nombre": nombre,
                "total": valor,
                "porcentaje": round(valor * 100 / maximo_grafico)
                if maximo_grafico
                else 0,
            }
            for nombre, valor in valores_grafico
        ]
        context["resumen"]["productos_activos_porcentaje"] = (
            round(
                context["resumen"]["productos_activos"]
                * 100
                / context["resumen"]["productos"]
            )
            if context["resumen"]["productos"]
            else 0
        )
        context["mensajes_recientes"] = (
            MensajeContacto.objects.order_by("-recibido")[:5]
            if usuario.has_perm("contacto.view_mensajecontacto")
            else []
        )
        return context


@method_decorator(administrador_panel_requerido, name="dispatch")
class PanelDocumentacionView(PanelContextMixin, TemplateView):
    template_name = "panel/documentacion.html"

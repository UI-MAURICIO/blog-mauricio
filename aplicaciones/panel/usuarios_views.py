from itertools import groupby

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.contrib.auth.models import Group, Permission
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.urls import reverse, reverse_lazy
from django.utils.decorators import method_decorator
from django.views.generic import CreateView, DeleteView, DetailView, FormView, ListView, UpdateView

from .views import PanelContextMixin
from .dashboard import recent_admin_activity
from .usuarios_forms import (
    PanelGroupForm,
    PanelSetPasswordForm,
    PanelUserCreationForm,
    PanelUserUpdateForm,
)
from aplicaciones.usuarios.permisos import superusuario_requerido


User = get_user_model()


@method_decorator(superusuario_requerido, name="dispatch")
class UsuariosListaView(PanelContextMixin, PermissionRequiredMixin, ListView):
    model = User
    context_object_name = "usuarios"
    template_name = "panel/seguridad/usuarios_lista.html"
    permission_required = f"{User._meta.app_label}.view_{User._meta.model_name}"
    raise_exception = True
    paginate_by = 20

    def get_queryset(self):
        queryset = (
            User.objects.select_related("perfil")
            .prefetch_related("groups")
            .order_by("username")
        )
        consulta = self.request.GET.get("q", "").strip()[:120]
        estado = self.request.GET.get("estado", "")
        tipo = self.request.GET.get("tipo", "")
        if consulta:
            queryset = queryset.filter(
                Q(username__icontains=consulta)
                | Q(first_name__icontains=consulta)
                | Q(last_name__icontains=consulta)
                | Q(email__icontains=consulta)
            )
        if estado in {"activo", "inactivo"}:
            queryset = queryset.filter(is_active=estado == "activo")
        if tipo in {"staff", "administrador"}:
            queryset = queryset.filter(is_staff=True, is_superuser=False)
        elif tipo in {"usuario", "cliente"}:
            queryset = queryset.filter(is_staff=False, is_superuser=False)
        elif tipo == "superusuario":
            queryset = queryset.filter(is_superuser=True)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filtros"] = self.request.GET
        parametros = self.request.GET.copy()
        parametros.pop("page", None)
        context["query_string"] = parametros.urlencode()
        context["nombre_modulo"] = "Usuarios"
        resumen = User.objects.aggregate(
            total=Count("pk"),
            activos=Count("pk", filter=Q(is_active=True)),
            administradores=Count("pk", filter=Q(is_staff=True, is_superuser=False)),
            clientes=Count("pk", filter=Q(is_staff=False, is_superuser=False)),
        )
        context["total_usuarios"] = resumen["total"]
        context["metricas_usuarios"] = [
            {
                "etiqueta": "Usuarios registrados",
                "total": resumen["total"],
                "descripcion": "Cuentas en el sistema (1 root único)",
                "url": reverse("panel:usuarios"),
            },
            {
                "etiqueta": "Cuentas activas",
                "total": resumen["activos"],
                "descripcion": "Con acceso habilitado",
                "url": f"{reverse('panel:usuarios')}?estado=activo",
            },
            {
                "etiqueta": "Administradores",
                "total": resumen["administradores"],
                "descripcion": "Legislados por el superusuario root",
                "url": f"{reverse('panel:usuarios')}?tipo=administrador",
            },
            {
                "etiqueta": "Clientes",
                "total": resumen["clientes"],
                "descripcion": "Cuentas de clientes del portal",
                "url": f"{reverse('panel:usuarios')}?tipo=cliente",
            },
        ]
        context["actividades_recientes"] = recent_admin_activity(self.request.user)
        return context


@method_decorator(superusuario_requerido, name="dispatch")
class UsuarioDetalleView(PanelContextMixin, PermissionRequiredMixin, DetailView):
    model = User
    context_object_name = "usuario"
    template_name = "panel/seguridad/usuario_detalle.html"
    permission_required = f"{User._meta.app_label}.view_{User._meta.model_name}"
    raise_exception = True

    def get_queryset(self):
        return User.objects.prefetch_related("groups__permissions")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["permisos_directos"] = self.object.user_permissions.select_related(
            "content_type"
        ).order_by("content_type__app_label", "content_type__model", "codename")
        return context


class UsuarioFormularioMixin(PanelContextMixin):
    template_name = "panel/seguridad/formulario.html"
    nombre_modulo = "Usuario"
    seccion_url = "panel:usuarios"

    def get_success_url(self):
        return reverse("panel:usuario_detalle", kwargs={"pk": self.object.pk})

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "nombre_modulo": self.nombre_modulo,
                "seccion_url": self.seccion_url,
                "titulo_formulario": (
                    "Editar usuario" if getattr(self, "object", None) else "Crear usuario"
                ),
                "descripcion_formulario": (
                    "Actualiza la cuenta, el acceso al Admin y los permisos asignados."
                    if getattr(self, "object", None)
                    else (
                        "Crea una cuenta con contraseña segura y permisos mínimos. "
                        "Los superusuarios se crean desde Django Admin."
                    )
                ),
            }
        )
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "La cuenta se guardó correctamente.")
        return response


@method_decorator(superusuario_requerido, name="dispatch")
class UsuarioCrearView(UsuarioFormularioMixin, PermissionRequiredMixin, CreateView):
    model = User
    form_class = PanelUserCreationForm
    permission_required = f"{User._meta.app_label}.add_{User._meta.model_name}"
    raise_exception = True

    def form_valid(self, form):
        self.object = form.save(commit=True, creado_por=self.request.user)
        messages.success(self.request, "La cuenta se guardó correctamente.")
        from django.shortcuts import redirect

        return redirect(self.get_success_url())


@method_decorator(superusuario_requerido, name="dispatch")
class UsuarioEditarView(UsuarioFormularioMixin, PermissionRequiredMixin, UpdateView):
    model = User
    form_class = PanelUserUpdateForm
    permission_required = f"{User._meta.app_label}.change_{User._meta.model_name}"
    raise_exception = True

    def get_queryset(self):
        return User.objects.filter(is_superuser=False)


@method_decorator(superusuario_requerido, name="dispatch")
class UsuarioContrasenaView(PanelContextMixin, PermissionRequiredMixin, FormView):
    form_class = PanelSetPasswordForm
    template_name = "panel/seguridad/contrasena.html"
    permission_required = f"{User._meta.app_label}.change_{User._meta.model_name}"
    raise_exception = True

    def dispatch(self, request, *args, **kwargs):
        self.usuario = get_object_or_404(
            User.objects.filter(is_superuser=False), pk=kwargs["pk"]
        )
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.usuario
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["usuario"] = self.usuario
        return context

    def form_valid(self, form):
        form.save()
        messages.success(self.request, "La contraseña se actualizó correctamente.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("panel:usuario_detalle", kwargs={"pk": self.usuario.pk})


@method_decorator(superusuario_requerido, name="dispatch")
class UsuarioEliminarView(PanelContextMixin, PermissionRequiredMixin, DeleteView):
    model = User
    context_object_name = "usuario"
    template_name = "panel/seguridad/confirmar_eliminacion.html"
    success_url = reverse_lazy("panel:usuarios")
    permission_required = f"{User._meta.app_label}.delete_{User._meta.model_name}"
    raise_exception = True

    def get_queryset(self):
        return User.objects.filter(is_superuser=False).exclude(pk=self.request.user.pk)

    def form_valid(self, form):
        messages.success(self.request, "La cuenta se eliminó correctamente.")
        return super().form_valid(form)


@method_decorator(superusuario_requerido, name="dispatch")
class GruposListaView(PanelContextMixin, PermissionRequiredMixin, ListView):
    model = Group
    context_object_name = "grupos"
    template_name = "panel/seguridad/grupos_lista.html"
    permission_required = "auth.view_group"
    raise_exception = True
    paginate_by = 20

    def get_queryset(self):
        consulta = self.request.GET.get("q", "").strip()[:120]
        queryset = Group.objects.annotate(
            total_miembros=Count("user", distinct=True),
            total_permisos=Count("permissions", distinct=True),
        ).order_by("name")
        return queryset.filter(name__icontains=consulta) if consulta else queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filtros"] = self.request.GET
        context["grupos_resumen"] = [
            {
                "grupo": grupo,
                "miembros": grupo.total_miembros,
                "permisos": grupo.total_permisos,
            }
            for grupo in context["grupos"]
        ]
        return context


class GrupoFormularioMixin(PanelContextMixin):
    model = Group
    form_class = PanelGroupForm
    template_name = "panel/seguridad/formulario.html"
    nombre_modulo = "Grupo"
    seccion_url = "panel:grupos"

    def get_success_url(self):
        return reverse("panel:grupos")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "nombre_modulo": self.nombre_modulo,
                "seccion_url": self.seccion_url,
                "titulo_formulario": (
                    "Editar grupo" if getattr(self, "object", None) else "Crear grupo"
                ),
                "descripcion_formulario": (
                    "Asigna los permisos mínimos necesarios a las cuentas de este grupo."
                ),
            }
        )
        return context

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        for field in form.fields.values():
            field.widget.attrs.setdefault("class", "panel-form-control")
        return form

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "El grupo se guardó correctamente.")
        return response


@method_decorator(superusuario_requerido, name="dispatch")
class GrupoCrearView(GrupoFormularioMixin, PermissionRequiredMixin, CreateView):
    permission_required = "auth.add_group"
    raise_exception = True


@method_decorator(superusuario_requerido, name="dispatch")
class GrupoEditarView(GrupoFormularioMixin, PermissionRequiredMixin, UpdateView):
    permission_required = "auth.change_group"
    raise_exception = True


@method_decorator(superusuario_requerido, name="dispatch")
class GrupoEliminarView(PanelContextMixin, PermissionRequiredMixin, DeleteView):
    model = Group
    context_object_name = "grupo"
    template_name = "panel/seguridad/confirmar_eliminacion.html"
    success_url = reverse_lazy("panel:grupos")
    permission_required = "auth.delete_group"
    raise_exception = True

    def form_valid(self, form):
        messages.success(self.request, "El grupo se eliminó correctamente.")
        return super().form_valid(form)


@method_decorator(superusuario_requerido, name="dispatch")
class PermisosListaView(PanelContextMixin, PermissionRequiredMixin, ListView):
    model = Permission
    context_object_name = "permisos"
    template_name = "panel/seguridad/permisos_lista.html"
    permission_required = "auth.view_permission"
    raise_exception = True
    paginate_by = 50

    def get_queryset(self):
        queryset = Permission.objects.select_related("content_type").order_by(
            "content_type__app_label", "content_type__model", "codename"
        )
        consulta = self.request.GET.get("q", "").strip()[:120]
        if consulta:
            queryset = queryset.filter(
                Q(codename__icontains=consulta)
                | Q(name__icontains=consulta)
                | Q(content_type__app_label__icontains=consulta)
                | Q(content_type__model__icontains=consulta)
            )
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        grupos = []
        for app_label, permisos in groupby(
            context["permisos"], key=lambda permiso: permiso.content_type.app_label
        ):
            registros = list(permisos)
            grupos.append(
                {
                    "aplicacion": app_label,
                    "permisos": registros,
                }
            )
        context["permisos_por_aplicacion"] = grupos
        context["filtros"] = self.request.GET
        context["total_permisos"] = Permission.objects.count()
        parametros = self.request.GET.copy()
        parametros.pop("page", None)
        context["query_string"] = parametros.urlencode()
        return context

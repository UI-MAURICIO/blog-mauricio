from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from aplicaciones.catalogo.models import EstadoContenido

from .views import PanelContextMixin, administrador_panel_requerido


class ContenidoPanelMixin:
    model = None
    nombre_modulo = ""
    seccion_url = ""
    nuevo_url = ""
    detalle_url = ""
    editar_url = ""
    eliminar_url = ""
    estado_url = ""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            "nombre_modulo": self.nombre_modulo,
            "seccion_url": self.seccion_url,
            "nuevo_url": self.nuevo_url,
            "detalle_url": self.detalle_url,
            "editar_url": self.editar_url,
            "eliminar_url": self.eliminar_url,
            "estado_url": self.estado_url,
        })
        return context


@method_decorator(administrador_panel_requerido, name="dispatch")
class ContenidoListaView(ContenidoPanelMixin, PanelContextMixin, PermissionRequiredMixin, ListView):
    context_object_name = "contenidos"
    template_name = "panel/contenido/lista.html"
    paginate_by = 15
    raise_exception = True

    def get_queryset(self):
        queryset = self.model.objects.all()
        consulta = self.request.GET.get("q", "").strip()[:120]
        estado = self.request.GET.get("estado", "")
        orden = self.request.GET.get("orden", "recientes")
        if consulta:
            queryset = queryset.filter(
                Q(titulo__icontains=consulta)
                | Q(resumen__icontains=consulta)
                | Q(descripcion__icontains=consulta)
            )
        if estado in EstadoContenido.values:
            queryset = queryset.filter(estado=estado)
        ordenes = {
            "recientes": ("-creado",),
            "antiguos": ("creado",),
            "titulo": ("titulo",),
            "publicacion": ("-fecha_publicacion", "-creado"),
        }
        return queryset.order_by(*ordenes.get(orden, ordenes["recientes"]))

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        parametros = self.request.GET.copy()
        parametros.pop("page", None)
        context["query_string"] = parametros.urlencode()
        context["filtros"] = self.request.GET
        context["estados"] = EstadoContenido.choices
        return context


@method_decorator(administrador_panel_requerido, name="dispatch")
class ContenidoDetalleView(ContenidoPanelMixin, PanelContextMixin, PermissionRequiredMixin, DetailView):
    context_object_name = "contenido"
    template_name = "panel/contenido/detalle.html"
    raise_exception = True


class ContenidoFormularioMixin(ContenidoPanelMixin, PanelContextMixin):
    template_name = "panel/contenido/formulario.html"

    def get_success_url(self):
        return reverse(self.detalle_url, kwargs={"pk": self.object.pk})

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f"{self.nombre_modulo} guardado correctamente.")
        return response


@method_decorator(administrador_panel_requerido, name="dispatch")
class ContenidoCrearView(ContenidoFormularioMixin, PermissionRequiredMixin, CreateView):
    raise_exception = True


@method_decorator(administrador_panel_requerido, name="dispatch")
class ContenidoEditarView(ContenidoFormularioMixin, PermissionRequiredMixin, UpdateView):
    raise_exception = True


@method_decorator(administrador_panel_requerido, name="dispatch")
class ContenidoEliminarView(ContenidoPanelMixin, PanelContextMixin, PermissionRequiredMixin, DeleteView):
    template_name = "panel/contenido/confirmar_eliminacion.html"
    raise_exception = True

    def get_success_url(self):
        return reverse(self.seccion_url)

    def form_valid(self, form):
        messages.success(self.request, f"{self.nombre_modulo} eliminado.")
        return super().form_valid(form)


@method_decorator(administrador_panel_requerido, name="dispatch")
class ContenidoEstadoView(ContenidoPanelMixin, PanelContextMixin, PermissionRequiredMixin, View):
    raise_exception = True

    def post(self, request, *args, **kwargs):
        contenido = get_object_or_404(self.model, pk=kwargs["pk"])
        estado = request.POST.get("estado")
        if estado not in EstadoContenido.values:
            raise PermissionDenied("El estado solicitado no es válido.")
        contenido.estado = estado
        contenido.save(update_fields=["estado", "fecha_publicacion", "actualizado"])
        messages.success(
            request,
            f"Estado actualizado: {contenido.get_estado_display().lower()}.",
        )
        return redirect(self.detalle_url, pk=contenido.pk)

from django.contrib import messages
from django.contrib.auth.decorators import permission_required
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils.decorators import method_decorator
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from aplicaciones.catalogo.models import EstadoContenido
from aplicaciones.publicaciones.models import Publicacion

from .forms import PublicacionForm
from .views import PanelContextMixin, administrador_panel_requerido


@method_decorator(administrador_panel_requerido, name="dispatch")
class PublicacionesListaView(PanelContextMixin, PermissionRequiredMixin, ListView):
    model = Publicacion
    context_object_name = "publicaciones"
    template_name = "panel/publicaciones/lista.html"
    paginate_by = 15
    permission_required = "publicaciones.view_publicacion"
    raise_exception = True

    def get_queryset(self):
        queryset = Publicacion.objects.all()
        consulta = self.request.GET.get("q", "").strip()[:120]
        tipo = self.request.GET.get("tipo", "")
        estado = self.request.GET.get("estado", "")
        orden = self.request.GET.get("orden", "recientes")
        if consulta:
            queryset = queryset.filter(
                Q(titulo__icontains=consulta)
                | Q(resumen__icontains=consulta)
                | Q(descripcion__icontains=consulta)
            )
        if tipo in Publicacion.Tipo.values:
            queryset = queryset.filter(tipo=tipo)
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
        context["tipos"] = Publicacion.Tipo.choices
        context["estados"] = EstadoContenido.choices
        context["total_publicaciones"] = Publicacion.objects.count()
        return context


@method_decorator(administrador_panel_requerido, name="dispatch")
class PublicacionDetalleView(PanelContextMixin, PermissionRequiredMixin, DetailView):
    model = Publicacion
    context_object_name = "publicacion"
    template_name = "panel/publicaciones/detalle.html"
    permission_required = "publicaciones.view_publicacion"
    raise_exception = True


class PublicacionFormMixin(PanelContextMixin):
    model = Publicacion
    form_class = PublicacionForm
    template_name = "panel/publicaciones/formulario.html"

    def get_success_url(self):
        return reverse("panel:publicacion_detalle", kwargs={"pk": self.object.pk})

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "La publicación se guardó correctamente.")
        return response


@method_decorator(administrador_panel_requerido, name="dispatch")
class PublicacionCrearView(PublicacionFormMixin, PermissionRequiredMixin, CreateView):
    permission_required = "publicaciones.add_publicacion"
    raise_exception = True


@method_decorator(administrador_panel_requerido, name="dispatch")
class PublicacionEditarView(PublicacionFormMixin, PermissionRequiredMixin, UpdateView):
    permission_required = "publicaciones.change_publicacion"
    raise_exception = True


@method_decorator(administrador_panel_requerido, name="dispatch")
class PublicacionEliminarView(PanelContextMixin, PermissionRequiredMixin, DeleteView):
    model = Publicacion
    context_object_name = "publicacion"
    template_name = "panel/publicaciones/confirmar_eliminacion.html"
    success_url = reverse_lazy("panel:publicaciones")
    permission_required = "publicaciones.delete_publicacion"
    raise_exception = True

    def form_valid(self, form):
        messages.success(self.request, "La publicación se eliminó.")
        return super().form_valid(form)


@administrador_panel_requerido
@permission_required("publicaciones.change_publicacion", raise_exception=True)
@require_POST
def cambiar_estado_publicacion(request, pk):
    publicacion = get_object_or_404(Publicacion, pk=pk)
    estado = request.POST.get("estado")
    if estado not in {
        EstadoContenido.BORRADOR,
        EstadoContenido.PUBLICADO,
        EstadoContenido.ARCHIVADO,
    }:
        raise PermissionDenied("El estado solicitado no es válido.")

    publicacion.estado = estado
    publicacion.save(update_fields=["estado", "fecha_publicacion", "actualizado"])
    messages.success(
        request,
        f"Estado actualizado: {publicacion.get_estado_display().lower()}.",
    )
    return redirect("panel:publicacion_detalle", pk=publicacion.pk)

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from aplicaciones.catalogo.models import Categoria

from .views import PanelContextMixin, administrador_panel_requerido


class RegistroCatalogoMixin:
    model = None
    nombre_modulo = ""
    seccion_url = ""
    nuevo_url = ""
    detalle_url = ""
    editar_url = ""
    eliminar_url = ""
    estado_url = ""
    columnas = ()
    detalle_campos = ()
    campo_estado = ""
    etiqueta_estado_activo = ""
    campos_busqueda = ()
    orden_predeterminado = "nombre"
    ordenes_permitidos = ("nombre",)
    ordenes = ()
    filtros_choices = ()
    relacion_filtro = ()
    select_related_fields = ()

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
            "columnas": self.columnas,
            "campo_estado": self.campo_estado,
            "etiqueta_estado_activo": self.etiqueta_estado_activo,
            "orden_predeterminado": getattr(self, "orden_predeterminado", ""),
            "ordenes": getattr(self, "ordenes", ()),
            "filtros_choices": self.filtros_choices,
            "relacion_filtro": self.relacion_filtro,
        })
        if self.relacion_filtro:
            context["categorias_filtro"] = Categoria.objects.all()
        return context


@method_decorator(administrador_panel_requerido, name="dispatch")
class RegistroCatalogoListaView(RegistroCatalogoMixin, PanelContextMixin, PermissionRequiredMixin, ListView):
    context_object_name = "registros"
    template_name = "panel/catalogo/lista.html"
    paginate_by = 20
    raise_exception = True

    def get_queryset(self):
        queryset = self.model.objects.all()
        if self.select_related_fields:
            queryset = queryset.select_related(*self.select_related_fields)
        consulta = self.request.GET.get("q", "").strip()[:120]
        if consulta and hasattr(self, "campos_busqueda"):
            filtros = Q()
            for campo in self.campos_busqueda:
                filtros |= Q(**{f"{campo}__icontains": consulta})
            queryset = queryset.filter(filtros)
        estado = self.request.GET.get("estado")
        if self.campo_estado and estado in {"activo", "archivado"}:
            queryset = queryset.filter(**{self.campo_estado: estado == "activo"})
        for parametro, _, campo, opciones in self.filtros_choices:
            valor = self.request.GET.get(parametro, "")
            if valor and valor in {opcion[0] for opcion in opciones}:
                queryset = queryset.filter(**{campo: valor})
        if self.relacion_filtro:
            parametro, campo = self.relacion_filtro
            valor = self.request.GET.get(parametro, "")
            if valor:
                queryset = queryset.filter(**{campo: valor})
        orden = self.request.GET.get("orden", self.orden_predeterminado)
        if orden not in getattr(self, "ordenes_permitidos", ("nombre",)):
            orden = self.orden_predeterminado
        return queryset.order_by(orden)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        parametros = self.request.GET.copy()
        parametros.pop("page", None)
        context["query_string"] = parametros.urlencode()
        context["filtros"] = self.request.GET
        context["filtros_choices"] = [
            {
                "nombre": nombre,
                "etiqueta": etiqueta,
                "opciones": opciones,
                "seleccionado": self.request.GET.get(nombre, ""),
            }
            for nombre, etiqueta, _, opciones in self.filtros_choices
        ]
        context["estado_filtro"] = self.request.GET.get("estado", "")
        context["estados_filtro"] = (
            (
                ("activo", self.etiqueta_estado_activo),
                ("archivado", "Archivado"),
            )
            if self.campo_estado
            else ()
        )
        context["categoria_filtro"] = self.request.GET.get("categoria", "")
        context["filas"] = [
            {
                "pk": registro.pk,
                "titulo": str(registro),
                "subtitulo": getattr(registro, "resumen", "")
                or getattr(registro, "descripcion", ""),
                "celdas": [
                    self._valor(registro, atributo)
                    for _, atributo in self.columnas
                ],
                "estado": self._estado(registro),
                "url": reverse(self.detalle_url, kwargs={"pk": registro.pk}),
            }
            for registro in context["registros"]
        ]
        return context

    @staticmethod
    def _valor(registro, atributo):
        display = getattr(registro, f"get_{atributo}_display", None)
        valor = display() if display else getattr(registro, atributo, "")
        if isinstance(valor, bool):
            return "Sí" if valor else "No"
        if hasattr(valor, "name"):
            return valor.name or "—"
        return "—" if valor in (None, "") else valor

    def _estado(self, registro):
        if not self.campo_estado:
            return ""
        valor = getattr(registro, self.campo_estado)
        if isinstance(valor, bool):
            return self.etiqueta_estado_activo if valor else "Archivado"
        display = getattr(registro, f"get_{self.campo_estado}_display", None)
        return display() if display else valor


@method_decorator(administrador_panel_requerido, name="dispatch")
class RegistroCatalogoDetalleView(RegistroCatalogoMixin, PanelContextMixin, PermissionRequiredMixin, DetailView):
    context_object_name = "registro"
    template_name = "panel/catalogo/detalle.html"
    raise_exception = True

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        estado = getattr(self.object, self.campo_estado) if self.campo_estado else None
        display = (
            getattr(self.object, f"get_{self.campo_estado}_display", None)
            if self.campo_estado
            else None
        )
        if display:
            context["estado_registro"] = display()
        elif isinstance(estado, bool):
            context["estado_registro"] = (
                self.etiqueta_estado_activo if estado else "Archivado"
            )
        else:
            context["estado_registro"] = estado
        context["registro_activo"] = bool(estado) if self.campo_estado else False
        context["detalles"] = []
        for atributo, etiqueta in self.detalle_campos:
            valor = getattr(self.object, atributo)
            display = getattr(self.object, f"get_{atributo}_display", None)
            if display:
                valor = display()
            if isinstance(valor, bool):
                valor = "Sí" if valor else "No"
            archivo_url = valor.url if hasattr(valor, "url") and valor else ""
            texto = getattr(valor, "name", valor)
            context["detalles"].append({
                "etiqueta": etiqueta,
                "valor": "—" if texto in (None, "") else texto,
                "url": archivo_url,
            })
        return context


class RegistroCatalogoFormularioMixin(RegistroCatalogoMixin, PanelContextMixin):
    template_name = "panel/catalogo/formulario.html"

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        for field in form.fields.values():
            field.widget.attrs.setdefault("class", "panel-form-control")
        return form

    def get_success_url(self):
        return reverse(self.detalle_url, kwargs={"pk": self.object.pk})

    def form_valid(self, form):
        if self.object is None and hasattr(form.instance, "subido_por_id"):
            form.instance.subido_por = self.request.user
        response = super().form_valid(form)
        messages.success(self.request, f"{self.nombre_modulo} guardado correctamente.")
        return response


@method_decorator(administrador_panel_requerido, name="dispatch")
class RegistroCatalogoCrearView(RegistroCatalogoFormularioMixin, PermissionRequiredMixin, CreateView):
    raise_exception = True


@method_decorator(administrador_panel_requerido, name="dispatch")
class RegistroCatalogoEditarView(RegistroCatalogoFormularioMixin, PermissionRequiredMixin, UpdateView):
    raise_exception = True


@method_decorator(administrador_panel_requerido, name="dispatch")
class RegistroCatalogoEliminarView(RegistroCatalogoMixin, PanelContextMixin, PermissionRequiredMixin, DeleteView):
    context_object_name = "registro"
    template_name = "panel/catalogo/confirmar_eliminacion.html"
    raise_exception = True

    def get_success_url(self):
        return reverse(self.seccion_url)

    def form_valid(self, form):
        messages.success(self.request, f"{self.nombre_modulo} eliminado.")
        return super().form_valid(form)


@method_decorator(administrador_panel_requerido, name="dispatch")
class RegistroCatalogoEstadoView(RegistroCatalogoMixin, PanelContextMixin, PermissionRequiredMixin, View):
    raise_exception = True

    def post(self, request, *args, **kwargs):
        registro = get_object_or_404(self.model, pk=kwargs["pk"])
        valor = request.POST.get("activo")
        if not self.campo_estado or valor not in {"true", "false"}:
            raise PermissionDenied("El estado solicitado no es válido.")
        setattr(registro, self.campo_estado, valor == "true")
        campos_actualizados = [self.campo_estado]
        if hasattr(registro, "actualizado"):
            campos_actualizados.append("actualizado")
        registro.save(update_fields=campos_actualizados)
        messages.success(
            request,
            f"{self.nombre_modulo} "
            f"{self.etiqueta_estado_activo.lower() if valor == 'true' else 'archivado'}.",
        )
        return redirect(self.detalle_url, pk=registro.pk)

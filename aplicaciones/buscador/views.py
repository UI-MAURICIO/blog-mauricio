from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import render

from aplicaciones.catalogo.models import Producto
from aplicaciones.proyectos.models import Proyecto
from aplicaciones.publicaciones.models import Publicacion
from aplicaciones.servicios.models import Servicio

from .forms import BusquedaForm


MAX_RESULTADOS_POR_MODULO = 120


def buscar(request):
    form = BusquedaForm(request.GET or None)
    resultados = []

    if form.is_valid():
        consulta = form.cleaned_data["q"].strip()
        categoria = form.cleaned_data["categoria"]
        etiqueta = form.cleaned_data["etiqueta"]
        tipo = form.cleaned_data["tipo"]

        if tipo in ("", "producto") and not etiqueta:
            productos_qs = Producto.objects.filter(activo=True).select_related(
                "categoria",
                "imagen",
            )
            if consulta:
                productos_qs = productos_qs.filter(
                    Q(nombre__icontains=consulta)
                    | Q(resumen__icontains=consulta)
                    | Q(descripcion__icontains=consulta)
                )
            if categoria:
                productos_qs = productos_qs.filter(categoria=categoria)
            for producto in productos_qs.order_by("orden", "-actualizado")[:MAX_RESULTADOS_POR_MODULO]:
                resultados.append({"objeto": producto, "clase": "producto"})

        modelos = []
        if tipo in ("", Publicacion.Tipo.ARTICULO, Publicacion.Tipo.REVISTA):
            tipo_publicacion = Publicacion.Tipo(tipo) if tipo else None
            modelos.append(("publicacion", Publicacion.objects.publicados(), tipo_publicacion))
        if tipo in ("", "proyecto"):
            modelos.append(("proyecto", Proyecto.objects.publicados(), None))
        if tipo in ("", "servicio"):
            modelos.append(("servicio", Servicio.objects.publicados(), None))

        for clase, queryset, tipo_publicacion in modelos:
            if consulta:
                queryset = queryset.filter(
                    Q(titulo__icontains=consulta)
                    | Q(resumen__icontains=consulta)
                    | Q(descripcion__icontains=consulta)
                )
            if categoria:
                queryset = queryset.filter(categorias=categoria)
            if etiqueta:
                queryset = queryset.filter(etiquetas=etiqueta)
            if tipo_publicacion:
                queryset = queryset.filter(tipo=tipo_publicacion)
            queryset = (
                queryset.order_by("-fecha_publicacion", "-creado")
                .prefetch_related("categorias")
                .distinct()[:MAX_RESULTADOS_POR_MODULO]
            )
            resultados.extend(
                {"objeto": objeto, "clase": clase}
                for objeto in queryset
            )

    resultados.sort(
        key=lambda resultado: (
            getattr(resultado["objeto"], "fecha_publicacion", None) or resultado["objeto"].actualizado,
            resultado["objeto"].creado,
        ),
        reverse=True,
    )
    pagina = Paginator(resultados, 12).get_page(request.GET.get("page"))
    return render(
        request,
        "buscador/resultados.html",
        {"form": form, "pagina": pagina, "resultados": pagina.object_list},
    )

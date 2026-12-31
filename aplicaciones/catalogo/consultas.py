from django.db.models import Q


ORDENES_PERMITIDOS = {
    "recientes": ("-fecha_publicacion", "-creado"),
    "antiguos": ("fecha_publicacion", "creado"),
    "titulo": ("titulo",),
}


def filtrar_contenidos(queryset, parametros):
    consulta = parametros.get("q", "").strip()[:120]
    if consulta:
        queryset = queryset.filter(
            Q(titulo__icontains=consulta)
            | Q(resumen__icontains=consulta)
            | Q(descripcion__icontains=consulta)
        )

    categoria = parametros.get("categoria", "").strip()
    if categoria:
        queryset = queryset.filter(categorias__slug=categoria)

    etiqueta = parametros.get("etiqueta", "").strip()
    if etiqueta:
        queryset = queryset.filter(etiquetas__slug=etiqueta)

    orden = parametros.get("orden", "recientes")
    return queryset.order_by(*ORDENES_PERMITIDOS.get(orden, ORDENES_PERMITIDOS["recientes"])).distinct()


def filtrar_videos(queryset):
    return queryset.filter(
        Q(archivo__iendswith=".mp4") | Q(archivo__iendswith=".webm")
    )

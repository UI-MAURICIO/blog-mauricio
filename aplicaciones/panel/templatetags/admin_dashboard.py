from django import template
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db.models import Count, Q
from django.urls import reverse

from aplicaciones.catalogo.models import (
    Categoria,
    EstadoContenido,
    Etiqueta,
    Producto,
    Recurso,
)
from aplicaciones.contacto.models import MensajeContacto
from aplicaciones.panel.dashboard import recent_admin_activity
from aplicaciones.proyectos.models import Proyecto
from aplicaciones.publicaciones.models import Publicacion
from aplicaciones.servicios.models import Servicio


register = template.Library()
User = get_user_model()


def _permiso(user, model, accion):
    meta = model._meta
    return user.has_perm(f"{meta.app_label}.{accion}_{meta.model_name}")


def _admin_changelist(model):
    meta = model._meta
    return reverse(f"admin:{meta.app_label}_{meta.model_name}_changelist")


def _admin_add(model):
    meta = model._meta
    return reverse(f"admin:{meta.app_label}_{meta.model_name}_add")


@register.simple_tag(takes_context=True)
def admin_dashboard(context):
    request = context["request"]
    user = request.user
    es_superusuario = bool(getattr(user, "is_superuser", False))

    pub_total = pub_pub = pub_borr = 0
    if _permiso(user, Publicacion, "view"):
        stats = Publicacion.objects.aggregate(
            total=Count("pk"),
            pub=Count("pk", filter=Q(estado=EstadoContenido.PUBLICADO)),
            borr=Count("pk", filter=Q(estado=EstadoContenido.BORRADOR)),
        )
        pub_total, pub_pub, pub_borr = stats["total"], stats["pub"], stats["borr"]

    proy_total = proy_pub = proy_borr = 0
    if _permiso(user, Proyecto, "view"):
        stats = Proyecto.objects.aggregate(
            total=Count("pk"),
            pub=Count("pk", filter=Q(estado=EstadoContenido.PUBLICADO)),
            borr=Count("pk", filter=Q(estado=EstadoContenido.BORRADOR)),
        )
        proy_total, proy_pub, proy_borr = stats["total"], stats["pub"], stats["borr"]

    serv_total = serv_pub = serv_borr = 0
    if _permiso(user, Servicio, "view"):
        stats = Servicio.objects.aggregate(
            total=Count("pk"),
            pub=Count("pk", filter=Q(estado=EstadoContenido.PUBLICADO)),
            borr=Count("pk", filter=Q(estado=EstadoContenido.BORRADOR)),
        )
        serv_total, serv_pub, serv_borr = stats["total"], stats["pub"], stats["borr"]

    prod_total = prod_act = prod_dest = 0
    if _permiso(user, Producto, "view"):
        stats = Producto.objects.aggregate(
            total=Count("pk"),
            act=Count("pk", filter=Q(activo=True)),
            dest=Count("pk", filter=Q(activo=True, destacado=True)),
        )
        prod_total, prod_act, prod_dest = stats["total"], stats["act"], stats["dest"]

    msg_total = msg_nuevos = msg_leidos = msg_resp = 0
    if _permiso(user, MensajeContacto, "view"):
        stats = MensajeContacto.objects.aggregate(
            total=Count("pk"),
            nuevos=Count("pk", filter=Q(estado=MensajeContacto.Estado.NUEVO)),
            leidos=Count("pk", filter=Q(estado=MensajeContacto.Estado.LEIDO)),
            resp=Count("pk", filter=Q(estado=MensajeContacto.Estado.RESPONDIDO)),
        )
        msg_total = stats["total"]
        msg_nuevos = stats["nuevos"]
        msg_leidos = stats["leidos"]
        msg_resp = stats["resp"]

    rec_total = rec_pub = rec_dest = 0
    if _permiso(user, Recurso, "view"):
        stats = Recurso.objects.aggregate(
            total=Count("pk"),
            pub=Count("pk", filter=Q(publicado=True)),
            dest=Count("pk", filter=Q(destacado=True)),
        )
        rec_total, rec_pub, rec_dest = stats["total"], stats["pub"], stats["dest"]

    cat_total = Categoria.objects.count() if _permiso(user, Categoria, "view") else 0
    etq_total = Etiqueta.objects.count() if _permiso(user, Etiqueta, "view") else 0

    usr_total = usr_activos = usr_super = 0
    if _permiso(user, User, "view"):
        stats = User.objects.aggregate(
            total=Count("pk"),
            activos=Count("pk", filter=Q(is_active=True)),
            supers=Count("pk", filter=Q(is_superuser=True)),
        )
        usr_total = stats["total"]
        usr_activos = stats["activos"]
        usr_super = stats["supers"]

    grp_total = Group.objects.count() if _permiso(user, Group, "view") else 0

    metricas_definicion = (
        (
            Publicacion,
            "Publicaciones publicadas",
            pub_pub,
            f"{pub_total} totales · {pub_borr} borradores",
        ),
        (
            Proyecto,
            "Proyectos publicados",
            proy_pub,
            f"{proy_total} totales · {proy_borr} borradores",
        ),
        (
            Servicio,
            "Servicios publicados",
            serv_pub,
            f"{serv_total} totales · {serv_borr} borradores",
        ),
        (
            Producto,
            "Productos activos",
            prod_act,
            f"{prod_total} en catálogo · {prod_dest} destacados",
        ),
        (
            MensajeContacto,
            "Solicitudes nuevas",
            msg_nuevos,
            f"{msg_total} recibidas · {msg_resp} respondidas",
        ),
        (
            Recurso,
            "Medios publicados",
            rec_pub,
            f"{rec_total} en biblioteca · {rec_dest} destacados",
        ),
        (
            Categoria,
            "Taxonomías activas",
            cat_total,
            f"{cat_total} categorías · {etq_total} etiquetas",
        ),
        (
            User,
            "Usuarios",
            usr_total,
            f"{usr_activos} activos · {grp_total} grupos",
        ),
    )

    metricas = []
    for model, etiqueta, total, descripcion in metricas_definicion:
        if not _permiso(user, model, "view"):
            continue
        metricas.append(
            {
                "etiqueta": etiqueta,
                "total": total,
                "descripcion": descripcion,
                "url": _admin_changelist(model),
            }
        )

    barras_candidatas = (
        (Publicacion, "Publicaciones", pub_total, f"{pub_pub} pub."),
        (Proyecto, "Proyectos", proy_total, f"{proy_pub} pub."),
        (Servicio, "Servicios", serv_total, f"{serv_pub} pub."),
        (Producto, "Productos", prod_total, f"{prod_act} act."),
        (Recurso, "Recursos", rec_total, f"{rec_pub} pub."),
        (MensajeContacto, "Mensajes", msg_total, f"{msg_nuevos} nuevos"),
    )
    distribucion = []
    for model, nombre, total, detalle in barras_candidatas:
        if not _permiso(user, model, "view"):
            continue
        distribucion.append(
            {
                "nombre": nombre,
                "total": total,
                "detalle": detalle,
                "url": _admin_changelist(model),
            }
        )
    max_distribucion = max((item["total"] for item in distribucion), default=0)
    for item in distribucion:
        item["porcentaje"] = (
            round(item["total"] * 100 / max_distribucion) if max_distribucion else 0
        )

    catalogo_salud = None
    if _permiso(user, Producto, "view"):
        conteo_estilos = dict(
            Producto.objects.values_list("estilo").annotate(total=Count("id"))
        )
        estilos = [
            {
                "etiqueta": etiqueta,
                "total": conteo_estilos.get(valor, 0),
                "url": f"{_admin_changelist(Producto)}?estilo__exact={valor}",
            }
            for valor, etiqueta in Producto.Estilo.choices
        ]
        catalogo_salud = {
            "total": prod_total,
            "activos": prod_act,
            "destacados": prod_dest,
            "porcentaje_activos": (
                round(prod_act * 100 / prod_total) if prod_total else 0
            ),
            "estilos": estilos,
            "url": _admin_changelist(Producto),
        }

    contacto_resumen = None
    if _permiso(user, MensajeContacto, "view"):
        mensajes = []
        puede_editar_msg = _permiso(user, MensajeContacto, "change")
        for msg in MensajeContacto.objects.order_by("-recibido")[:5]:
            mensajes.append(
                {
                    "objeto": msg,
                    "url": (
                        reverse(
                            "admin:contacto_mensajecontacto_change",
                            args=[msg.pk],
                        )
                        if puede_editar_msg
                        else _admin_changelist(MensajeContacto)
                    ),
                }
            )
        contacto_resumen = {
            "total": msg_total,
            "nuevos": msg_nuevos,
            "leidos": msg_leidos,
            "respondidos": msg_resp,
            "recientes": mensajes,
            "url": _admin_changelist(MensajeContacto),
        }

    areas_definicion = (
        (
            "01 / Editorial y portafolio",
            "Contenido del sitio",
            (
                (
                    "Contenido editorial",
                    Publicacion,
                    "Artículos y revistas del journal.",
                    f"{pub_pub}/{pub_total} publicados",
                    "panel:publicaciones",
                    "publicaciones:lista",
                ),
                (
                    "Proyectos",
                    Proyecto,
                    "Portafolio y casos de trabajo.",
                    f"{proy_pub}/{proy_total} publicados",
                    "panel:proyectos",
                    "proyectos:lista",
                ),
                (
                    "Servicios",
                    Servicio,
                    "Capacidades y oferta del estudio.",
                    f"{serv_pub}/{serv_total} publicados",
                    "panel:servicios",
                    "servicios:lista",
                ),
            ),
        ),
        (
            "02 / Catálogo, taxonomías y medios",
            "Operación comercial",
            (
                (
                    "Catálogo de soluciones",
                    Producto,
                    "Productos, precios desde y estilos.",
                    f"{prod_act}/{prod_total} activos",
                    "panel:catalogo_productos",
                    "catalogo:lista",
                ),
                (
                    "Categorías",
                    Categoria,
                    "Clasificación transversal de contenido.",
                    f"{cat_total} categorías",
                    "panel:catalogo_categorias",
                    "",
                ),
                (
                    "Etiquetas",
                    Etiqueta,
                    "Etiquetas editoriales y filtros.",
                    f"{etq_total} etiquetas",
                    "panel:catalogo_etiquetas",
                    "",
                ),
                (
                    "Biblioteca multimedia",
                    Recurso,
                    "Imágenes, audio, video y PDFs.",
                    f"{rec_pub}/{rec_total} publicados",
                    "panel:catalogo_recursos",
                    "catalogo:galeria",
                ),
            ),
        ),
        (
            "03 / Atención, equipo y permisos",
            "Gestión interna",
            (
                (
                    "Solicitudes de contacto",
                    MensajeContacto,
                    "Bandeja de cotizaciones y mensajes.",
                    f"{msg_nuevos} nuevos · {msg_total} total",
                    "panel:mensajes_contacto",
                    "contacto:formulario",
                ),
                (
                    "Usuarios",
                    User,
                    "Cuentas del equipo y superusuarios.",
                    f"{usr_activos}/{usr_total} activos ({usr_super} super)",
                    "panel:usuarios",
                    "",
                ),
                (
                    "Grupos y permisos",
                    Group,
                    "Roles y permisos granulares.",
                    f"{grp_total} grupos",
                    "panel:grupos",
                    "",
                ),
            ),
        ),
    )

    areas = []
    modulos = []
    for indice, titulo, items in areas_definicion:
        modulos_area = []
        for etiqueta, model, descripcion, resumen, panel_name, public_name in items:
            puede_ver = _permiso(user, model, "view") or _permiso(
                user, model, "change"
            )
            puede_agregar = _permiso(user, model, "add")
            if not puede_ver and not puede_agregar:
                continue
            item = {
                "etiqueta": etiqueta,
                "descripcion": descripcion,
                "resumen": resumen if _permiso(user, model, "view") else "",
                "url": _admin_changelist(model) if puede_ver else "",
                "crear_url": _admin_add(model) if puede_agregar else "",
                "panel_url": reverse(panel_name)
                if es_superusuario and panel_name
                else "",
                "sitio_url": reverse(public_name) if public_name else "",
                "accion": "Administrar" if puede_ver else "Crear registro",
            }
            modulos_area.append(item)
            modulos.append(item)
        if modulos_area:
            areas.append(
                {
                    "indice": indice,
                    "titulo": titulo,
                    "modulos": modulos_area,
                }
            )

    rutas_ecosistema = [
        {
            "etiqueta": "Sitio público",
            "detalle": "Portada editorial",
            "url": reverse("inicio:principal"),
        },
        {
            "etiqueta": "Catálogo",
            "detalle": "Vista comercial",
            "url": reverse("catalogo:lista"),
        },
        {
            "etiqueta": "Galería multimedia",
            "detalle": "Recursos públicos",
            "url": reverse("catalogo:galeria"),
        },
        {
            "etiqueta": "Buscador global",
            "detalle": "Búsqueda unificada",
            "url": reverse("buscador:buscar"),
        },
        {
            "etiqueta": "Sitemap XML",
            "detalle": "Indexación SEO",
            "url": reverse("django_sitemap"),
        },
        {
            "etiqueta": "Estado /healthz/",
            "detalle": "Diagnóstico BD",
            "url": reverse("healthcheck"),
        },
    ]
    if es_superusuario:
        rutas_ecosistema = [
            {
                "etiqueta": "Panel privado",
                "detalle": "Centro de control",
                "url": reverse("panel:inicio"),
            },
            {
                "etiqueta": "Catálogo de permisos",
                "detalle": "Matriz de accesos",
                "url": reverse("panel:permisos_catalogo"),
            },
            {
                "etiqueta": "Guías del sistema",
                "detalle": "Documentación interna",
                "url": reverse("panel:documentacion"),
            },
            *rutas_ecosistema,
        ]

    return {
        "admin_metricas": metricas,
        "admin_distribucion": distribucion,
        "admin_catalogo_salud": catalogo_salud,
        "admin_contacto_resumen": contacto_resumen,
        "admin_areas": areas,
        "admin_modulos": modulos,
        "admin_ecosistema": rutas_ecosistema,
        "admin_actividades": recent_admin_activity(user, limit=8),
    }

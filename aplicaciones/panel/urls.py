from django.urls import path

from aplicaciones.catalogo.models import Categoria, Etiqueta, Producto, Recurso
from aplicaciones.proyectos.models import Proyecto
from aplicaciones.servicios.models import Servicio

from .catalogo_views import (
    RegistroCatalogoCrearView,
    RegistroCatalogoDetalleView,
    RegistroCatalogoEditarView,
    RegistroCatalogoEliminarView,
    RegistroCatalogoEstadoView,
    RegistroCatalogoListaView,
)
from .contacto_views import (
    MensajeContactoApiView,
    MensajeContactoDetalleView,
    MensajeContactoEliminarView,
    MensajeContactoEstadoView,
    MensajeContactoResponderView,
    MensajesContactoListaView,
    PanelNotificacionesView,
)
from .contenido_views import (
    ContenidoCrearView,
    ContenidoDetalleView,
    ContenidoEditarView,
    ContenidoEliminarView,
    ContenidoEstadoView,
    ContenidoListaView,
)
from .forms import (
    CategoriaForm,
    EtiquetaForm,
    ProductoForm,
    ProyectoForm,
    RecursoForm,
    ServicioForm,
)
from .otp_views import PanelSeguridad2FAView
from .pagos_views import (
    ConfiguracionPagoPanelView,
    PagoDetallePanelView,
    PagosListaPanelView,
)
from .publicaciones import (
    PublicacionCrearView,
    PublicacionDetalleView,
    PublicacionEditarView,
    PublicacionEliminarView,
    PublicacionesListaView,
    cambiar_estado_publicacion,
)
from .usuarios_views import (
    GrupoCrearView,
    GrupoEditarView,
    GrupoEliminarView,
    GruposListaView,
    PermisosListaView,
    UsuarioContrasenaView,
    UsuarioCrearView,
    UsuarioDetalleView,
    UsuarioEditarView,
    UsuarioEliminarView,
    UsuariosListaView,
)
from .views import (
    PanelDocumentacionView,
    PanelInicioView,
    PanelLoginView,
    PanelLogoutView,
)


def rutas_catalogo(
    prefijo,
    clave,
    modelo,
    formulario,
    titulo,
    columnas,
    detalle_campos,
    campos_busqueda,
    *,
    campo_estado="",
    etiqueta_estado_activo="",
    orden_predeterminado="nombre",
    ordenes_permitidos=("nombre",),
    filtros_choices=(),
    relacion_filtro=(),
    select_related_fields=(),
):
    seccion_url = f"panel:catalogo_{clave}s"
    nuevo_url = f"panel:catalogo_{clave}_nuevo"
    detalle_url = f"panel:catalogo_{clave}_detalle"
    editar_url = f"panel:catalogo_{clave}_editar"
    eliminar_url = f"panel:catalogo_{clave}_eliminar"
    estado_url = f"panel:catalogo_{clave}_estado"
    base = {
        "model": modelo,
        "nombre_modulo": titulo,
        "seccion_url": seccion_url,
        "nuevo_url": nuevo_url,
        "detalle_url": detalle_url,
        "editar_url": editar_url,
        "eliminar_url": eliminar_url,
        "estado_url": estado_url,
        "columnas": columnas,
        "detalle_campos": detalle_campos,
        "campo_estado": campo_estado,
        "etiqueta_estado_activo": etiqueta_estado_activo,
        "filtros_choices": filtros_choices,
        "relacion_filtro": relacion_filtro,
    }
    app_label = modelo._meta.app_label
    model_name = modelo._meta.model_name
    listado = {
        **base,
        "permission_required": f"{app_label}.view_{model_name}",
        "campos_busqueda": campos_busqueda,
        "select_related_fields": select_related_fields,
        "orden_predeterminado": orden_predeterminado,
        "ordenes_permitidos": ordenes_permitidos,
        "ordenes": tuple(
            (
                orden,
                {
                    "nombre": "Nombre A–Z",
                    "-nombre": "Nombre Z–A",
                    "orden": "Menor orden",
                    "-orden": "Mayor orden",
                    "creado": "Más antiguos",
                    "-creado": "Más recientes",
                    "slug": "Slug A–Z",
                    "-slug": "Slug Z–A",
                }.get(orden, orden.replace("_", " ").capitalize()),
            )
            for orden in ordenes_permitidos
        ),
    }
    formulario_kwargs = {**base, "form_class": formulario}
    estado_kwargs = {
        **base,
        "permission_required": f"{app_label}.change_{model_name}",
    }
    return [
        path(
            f"{prefijo}/",
            RegistroCatalogoListaView.as_view(**listado),
            name=f"catalogo_{clave}s",
        ),
        path(
            f"{prefijo}/nuevo/",
            RegistroCatalogoCrearView.as_view(
                **formulario_kwargs,
                permission_required=f"{app_label}.add_{model_name}",
            ),
            name=f"catalogo_{clave}_nuevo",
        ),
        path(
            f"{prefijo}/<int:pk>/",
            RegistroCatalogoDetalleView.as_view(
                **base,
                permission_required=f"{app_label}.view_{model_name}",
            ),
            name=f"catalogo_{clave}_detalle",
        ),
        path(
            f"{prefijo}/<int:pk>/editar/",
            RegistroCatalogoEditarView.as_view(
                **formulario_kwargs,
                permission_required=f"{app_label}.change_{model_name}",
            ),
            name=f"catalogo_{clave}_editar",
        ),
        path(
            f"{prefijo}/<int:pk>/eliminar/",
            RegistroCatalogoEliminarView.as_view(
                **base,
                permission_required=f"{app_label}.delete_{model_name}",
            ),
            name=f"catalogo_{clave}_eliminar",
        ),
        path(
            f"{prefijo}/<int:pk>/estado/",
            RegistroCatalogoEstadoView.as_view(**estado_kwargs),
            name=f"catalogo_{clave}_estado",
        ),
    ]


app_name = "panel"
urlpatterns = [
    path("iniciar-sesion/", PanelLoginView.as_view(), name="login"),
    path("cerrar-sesion/", PanelLogoutView.as_view(), name="logout"),
    path("usuarios/", UsuariosListaView.as_view(), name="usuarios"),
    path("usuarios/nuevo/", UsuarioCrearView.as_view(), name="usuario_nuevo"),
    path("usuarios/<int:pk>/", UsuarioDetalleView.as_view(), name="usuario_detalle"),
    path(
        "usuarios/<int:pk>/editar/",
        UsuarioEditarView.as_view(),
        name="usuario_editar",
    ),
    path(
        "usuarios/<int:pk>/contrasena/",
        UsuarioContrasenaView.as_view(),
        name="usuario_contrasena",
    ),
    path(
        "usuarios/<int:pk>/eliminar/",
        UsuarioEliminarView.as_view(),
        name="usuario_eliminar",
    ),
    path("permisos/", GruposListaView.as_view(), name="grupos"),
    path(
        "permisos/grupos/nuevo/",
        GrupoCrearView.as_view(),
        name="grupo_nuevo",
    ),
    path(
        "permisos/grupos/<int:pk>/editar/",
        GrupoEditarView.as_view(),
        name="grupo_editar",
    ),
    path(
        "permisos/grupos/<int:pk>/eliminar/",
        GrupoEliminarView.as_view(),
        name="grupo_eliminar",
    ),
    path(
        "permisos/catalogo/",
        PermisosListaView.as_view(),
        name="permisos_catalogo",
    ),
    path("contacto/", MensajesContactoListaView.as_view(), name="mensajes_contacto"),
    path(
        "contacto/notificaciones/",
        PanelNotificacionesView.as_view(),
        name="notificaciones_movil",
    ),
    path(
        "contacto/<int:pk>/",
        MensajeContactoDetalleView.as_view(),
        name="mensaje_contacto_detalle",
    ),
    path(
        "contacto/<int:pk>/estado/",
        MensajeContactoEstadoView.as_view(),
        name="mensaje_contacto_estado",
    ),
    path(
        "contacto/<int:pk>/responder/",
        MensajeContactoResponderView.as_view(),
        name="mensaje_contacto_responder",
    ),
    path(
        "contacto/<int:pk>/api/",
        MensajeContactoApiView.as_view(),
        name="mensaje_contacto_api",
    ),
    path(
        "contacto/<int:pk>/eliminar/",
        MensajeContactoEliminarView.as_view(),
        name="mensaje_contacto_eliminar",
    ),
    *rutas_catalogo(
        "catalogo/productos",
        "producto",
        Producto,
        ProductoForm,
        "Producto",
        (("Categoría", "categoria"), ("Estilo", "estilo"), ("Orden", "orden")),
        (
            ("slug", "Slug"),
            ("categoria", "Categoría"),
            ("resumen", "Resumen"),
            ("descripcion", "Descripción"),
            ("estilo", "Estilo"),
            ("imagen", "Imagen"),
            ("precio_desde", "Precio desde"),
            ("destacado", "Destacado"),
            ("activo", "Activo"),
            ("orden", "Orden"),
        ),
        ("nombre", "resumen", "descripcion"),
        filtros_choices=(
            ("estilo", "Estilo", "estilo", Producto.Estilo.choices),
        ),
        relacion_filtro=("categoria", "categoria__slug"),
        campo_estado="activo",
        etiqueta_estado_activo="Activo",
        select_related_fields=("categoria",),
        orden_predeterminado="orden",
        ordenes_permitidos=("nombre", "orden", "-orden", "creado", "-creado"),
    ),
    *rutas_catalogo(
        "catalogo/categorias",
        "categoria",
        Categoria,
        CategoriaForm,
        "Categoría",
        (("Slug", "slug"), ("Descripción", "descripcion")),
        (("slug", "Slug"), ("descripcion", "Descripción")),
        ("nombre", "descripcion"),
        orden_predeterminado="nombre",
        ordenes_permitidos=("nombre", "slug", "-nombre", "-slug"),
    ),
    *rutas_catalogo(
        "catalogo/etiquetas",
        "etiqueta",
        Etiqueta,
        EtiquetaForm,
        "Etiqueta",
        (("Slug", "slug"),),
        (("slug", "Slug"),),
        ("nombre",),
        orden_predeterminado="nombre",
        ordenes_permitidos=("nombre", "slug", "-nombre", "-slug"),
    ),
    *rutas_catalogo(
        "catalogo/recursos",
        "recurso",
        Recurso,
        RecursoForm,
        "Recurso multimedia",
        (("Archivo", "archivo"), ("Destacado", "destacado"), ("Orden", "orden")),
        (
            ("archivo", "Archivo"),
            ("texto_alternativo", "Texto alternativo"),
            ("publicado", "Publicado"),
            ("destacado", "Destacado"),
            ("orden", "Orden"),
            ("creado", "Fecha de carga"),
        ),
        ("nombre", "texto_alternativo"),
        campo_estado="publicado",
        etiqueta_estado_activo="Publicado",
        orden_predeterminado="-creado",
        ordenes_permitidos=("nombre", "-nombre", "creado", "-creado", "orden", "-orden"),
    ),
    path(
        "proyectos/",
        ContenidoListaView.as_view(
            model=Proyecto,
            nombre_modulo="Proyecto",
            seccion_url="panel:proyectos",
            nuevo_url="panel:proyecto_nuevo",
            detalle_url="panel:proyecto_detalle",
            permission_required="proyectos.view_proyecto",
        ),
        name="proyectos",
    ),
    path(
        "proyectos/nuevo/",
        ContenidoCrearView.as_view(
            model=Proyecto,
            form_class=ProyectoForm,
            nombre_modulo="Proyecto",
            seccion_url="panel:proyectos",
            nuevo_url="panel:proyecto_nuevo",
            detalle_url="panel:proyecto_detalle",
            permission_required="proyectos.add_proyecto",
        ),
        name="proyecto_nuevo",
    ),
    path(
        "proyectos/<int:pk>/",
        ContenidoDetalleView.as_view(
            model=Proyecto,
            nombre_modulo="Proyecto",
            seccion_url="panel:proyectos",
            nuevo_url="panel:proyecto_nuevo",
            detalle_url="panel:proyecto_detalle",
            editar_url="panel:proyecto_editar",
            eliminar_url="panel:proyecto_eliminar",
            estado_url="panel:proyecto_estado",
            permission_required="proyectos.view_proyecto",
        ),
        name="proyecto_detalle",
    ),
    path(
        "proyectos/<int:pk>/editar/",
        ContenidoEditarView.as_view(
            model=Proyecto,
            form_class=ProyectoForm,
            nombre_modulo="Proyecto",
            seccion_url="panel:proyectos",
            nuevo_url="panel:proyecto_nuevo",
            detalle_url="panel:proyecto_detalle",
            permission_required="proyectos.change_proyecto",
        ),
        name="proyecto_editar",
    ),
    path(
        "proyectos/<int:pk>/eliminar/",
        ContenidoEliminarView.as_view(
            model=Proyecto,
            nombre_modulo="Proyecto",
            seccion_url="panel:proyectos",
            nuevo_url="panel:proyecto_nuevo",
            detalle_url="panel:proyecto_detalle",
            permission_required="proyectos.delete_proyecto",
        ),
        name="proyecto_eliminar",
    ),
    path(
        "proyectos/<int:pk>/estado/",
        ContenidoEstadoView.as_view(
            model=Proyecto,
            nombre_modulo="Proyecto",
            seccion_url="panel:proyectos",
            nuevo_url="panel:proyecto_nuevo",
            detalle_url="panel:proyecto_detalle",
            permission_required="proyectos.change_proyecto",
        ),
        name="proyecto_estado",
    ),
    path(
        "servicios/",
        ContenidoListaView.as_view(
            model=Servicio,
            nombre_modulo="Servicio",
            seccion_url="panel:servicios",
            nuevo_url="panel:servicio_nuevo",
            detalle_url="panel:servicio_detalle",
            permission_required="servicios.view_servicio",
        ),
        name="servicios",
    ),
    path(
        "servicios/nuevo/",
        ContenidoCrearView.as_view(
            model=Servicio,
            form_class=ServicioForm,
            nombre_modulo="Servicio",
            seccion_url="panel:servicios",
            nuevo_url="panel:servicio_nuevo",
            detalle_url="panel:servicio_detalle",
            permission_required="servicios.add_servicio",
        ),
        name="servicio_nuevo",
    ),
    path(
        "servicios/<int:pk>/",
        ContenidoDetalleView.as_view(
            model=Servicio,
            nombre_modulo="Servicio",
            seccion_url="panel:servicios",
            nuevo_url="panel:servicio_nuevo",
            detalle_url="panel:servicio_detalle",
            editar_url="panel:servicio_editar",
            eliminar_url="panel:servicio_eliminar",
            estado_url="panel:servicio_estado",
            permission_required="servicios.view_servicio",
        ),
        name="servicio_detalle",
    ),
    path(
        "servicios/<int:pk>/editar/",
        ContenidoEditarView.as_view(
            model=Servicio,
            form_class=ServicioForm,
            nombre_modulo="Servicio",
            seccion_url="panel:servicios",
            nuevo_url="panel:servicio_nuevo",
            detalle_url="panel:servicio_detalle",
            permission_required="servicios.change_servicio",
        ),
        name="servicio_editar",
    ),
    path(
        "servicios/<int:pk>/eliminar/",
        ContenidoEliminarView.as_view(
            model=Servicio,
            nombre_modulo="Servicio",
            seccion_url="panel:servicios",
            nuevo_url="panel:servicio_nuevo",
            detalle_url="panel:servicio_detalle",
            permission_required="servicios.delete_servicio",
        ),
        name="servicio_eliminar",
    ),
    path(
        "servicios/<int:pk>/estado/",
        ContenidoEstadoView.as_view(
            model=Servicio,
            nombre_modulo="Servicio",
            seccion_url="panel:servicios",
            nuevo_url="panel:servicio_nuevo",
            detalle_url="panel:servicio_detalle",
            permission_required="servicios.change_servicio",
        ),
        name="servicio_estado",
    ),
    path("publicaciones/", PublicacionesListaView.as_view(), name="publicaciones"),
    path("publicaciones/nueva/", PublicacionCrearView.as_view(), name="publicacion_nueva"),
    path(
        "publicaciones/<int:pk>/",
        PublicacionDetalleView.as_view(),
        name="publicacion_detalle",
    ),
    path(
        "publicaciones/<int:pk>/editar/",
        PublicacionEditarView.as_view(),
        name="publicacion_editar",
    ),
    path(
        "publicaciones/<int:pk>/eliminar/",
        PublicacionEliminarView.as_view(),
        name="publicacion_eliminar",
    ),
    path(
        "publicaciones/<int:pk>/estado/",
        cambiar_estado_publicacion,
        name="publicacion_estado",
    ),
    path("", PanelInicioView.as_view(), name="inicio"),
    path("seguridad/2fa/", PanelSeguridad2FAView.as_view(), name="seguridad_2fa"),
    path("pagos/", PagosListaPanelView.as_view(), name="pagos"),
    path("pagos/configuracion/", ConfiguracionPagoPanelView.as_view(), name="pagos_configuracion"),
    path("pagos/<int:pk>/", PagoDetallePanelView.as_view(), name="pago_detalle"),
    path("documentacion/", PanelDocumentacionView.as_view(), name="documentacion"),
]

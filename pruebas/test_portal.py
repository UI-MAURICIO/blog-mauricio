from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from django.utils import timezone

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.admin.models import ADDITION, LogEntry
from django.contrib.contenttypes.models import ContentType
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from aplicaciones.catalogo.models import (
    Categoria,
    EstadoContenido,
    Etiqueta,
    Producto,
    Recurso,
)
from aplicaciones.contacto.models import MensajeContacto
from aplicaciones.proyectos.models import Proyecto
from aplicaciones.publicaciones.models import Publicacion
from aplicaciones.servicios.models import Servicio


class PortalTests(TestCase):
    def setUp(self):
        cache.clear()
        self.categoria = Categoria.objects.create(nombre="Desarrollo")
        self.etiqueta = Etiqueta.objects.create(nombre="Django")

    def crear_publicacion(self, **kwargs):
        valores = {
            "titulo": "Revista de ingeniería",
            "descripcion": "Contenido sobre desarrollo de software",
            "tipo": Publicacion.Tipo.REVISTA,
            "estado": EstadoContenido.PUBLICADO,
        }
        valores.update(kwargs)
        publicacion = Publicacion.objects.create(**valores)
        publicacion.categorias.add(self.categoria)
        publicacion.etiquetas.add(self.etiqueta)
        return publicacion

    def test_inicio_renderiza_la_portada_con_secciones(self):
        response = self.client.get(reverse("inicio:principal"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Lo que haces merece un")
        self.assertContains(response, reverse("catalogo:lista"))
        self.assertNotContains(response, "studio-video-gallery")

    def test_inicio_y_galeria_muestran_solo_videos_publicados(self):
        with TemporaryDirectory() as carpeta_medios:
            with override_settings(MEDIA_ROOT=carpeta_medios):
                Recurso.objects.create(
                    nombre="Video del estudio",
                    archivo=ContentFile(b"video", name="estudio.mp4"),
                    publicado=True,
                )
                Recurso.objects.create(
                    nombre="Video web",
                    archivo=ContentFile(b"video", name="proceso.webm"),
                    publicado=True,
                )
                Recurso.objects.create(
                    nombre="Video privado",
                    archivo=ContentFile(b"video", name="privado.mp4"),
                    publicado=False,
                )
                Recurso.objects.create(
                    nombre="Imagen publicada",
                    archivo=ContentFile(b"imagen", name="imagen.jpg"),
                    publicado=True,
                )

                inicio = self.client.get(reverse("inicio:principal"))
                galeria = self.client.get(
                    reverse("catalogo:galeria"),
                    {"tipo": "videos"},
                )

                self.assertContains(inicio, "Galería de videos del estudio")
                self.assertContains(inicio, "Video del estudio")
                self.assertContains(inicio, "Video web")
                self.assertContains(inicio, 'controls preload="metadata" playsinline')
                self.assertNotContains(inicio, "Video privado")
                self.assertNotContains(inicio, "Imagen publicada")
                self.assertContains(galeria, "Video del estudio")
                self.assertContains(galeria, "Video web")
                self.assertNotContains(galeria, "Video privado")

    def test_solo_muestra_contenido_publicado(self):
        publicada = self.crear_publicacion()
        Publicacion.objects.create(
            titulo="Borrador interno",
            descripcion="Todavía no publicar",
        )

        response = self.client.get(reverse("publicaciones:lista"))

        self.assertContains(response, publicada.titulo)
        self.assertNotContains(response, "Borrador interno")

    def test_no_expone_detalles_de_borradores(self):
        borrador = Publicacion.objects.create(
            titulo="Documento privado",
            descripcion="Contenido no publicado",
        )

        response = self.client.get(borrador.get_absolute_url())

        self.assertEqual(response.status_code, 404)

    def test_filtros_de_categoria_etiqueta_y_busqueda(self):
        proyecto = Proyecto.objects.create(
            titulo="Portal Django",
            descripcion="Desarrollo de plataforma profesional",
            estado=EstadoContenido.PUBLICADO,
        )
        proyecto.categorias.add(self.categoria)
        proyecto.etiquetas.add(self.etiqueta)

        response = self.client.get(
            reverse("proyectos:lista"),
            {
                "q": "plataforma",
                "categoria": self.categoria.slug,
                "etiqueta": self.etiqueta.slug,
            },
        )

        self.assertContains(response, proyecto.titulo)

    def test_busqueda_global_encuentra_proyectos_y_servicios(self):
        proyecto = Proyecto.objects.create(
            titulo="Migración de datos",
            descripcion="Arquitectura de datos",
            estado=EstadoContenido.PUBLICADO,
        )
        servicio = Servicio.objects.create(
            titulo="Consultoría de sistemas",
            descripcion="Asesoría profesional",
            estado=EstadoContenido.PUBLICADO,
        )

        response = self.client.get(reverse("buscador:buscar"), {"q": "a"})

        self.assertContains(response, proyecto.titulo)
        self.assertContains(response, servicio.titulo)

    def test_panel_requiere_usuario_personal(self):
        response = self.client.get(reverse("panel:inicio"))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("panel:login"), response.url)
        self.assertIn(reverse("panel:inicio"), response.url)

    def test_acceso_al_panel_se_muestra_en_la_navegacion(self):
        response = self.client.get(reverse("inicio:principal"))

        self.assertContains(response, reverse("panel:login"))
        self.assertContains(response, "Administradores")

    def test_burbuja_global_ofrece_asistente_y_whatsapp_directo(self):
        response = self.client.get(reverse("inicio:principal"))

        self.assertContains(response, 'data-chat-toggle')
        self.assertContains(response, 'data-chat-open')
        self.assertContains(response, 'href="https://wa.me/584241337866?text=')
        self.assertContains(response, 'aria-keyshortcuts="ArrowUp ArrowDown ArrowLeft ArrowRight"')

    def test_login_del_panel_muestra_formulario_personalizado(self):
        response = self.client.get(reverse("panel:login"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "is-panel-login")
        self.assertContains(response, "Tu espacio para hacer que todo funcione")
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, 'class="panel-login-input"')

    def test_superusuario_inicia_sesion_desde_el_login_del_panel(self):
        usuario = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="prueba-segura-123",
        )

        response = self.client.post(
            reverse("panel:login"),
            {"username": usuario.username, "password": "prueba-segura-123"},
        )

        self.assertRedirects(response, reverse("panel:inicio"))
        self.assertTrue(response.wsgi_request.user.is_superuser)

    def test_usuario_sin_permisos_no_inicia_sesion_en_el_panel(self):
        usuario = get_user_model().objects.create_user(
            username="editor",
            password="prueba-segura-123",
        )

        response = self.client.post(
            reverse("panel:login"),
            {"username": usuario.username, "password": "prueba-segura-123"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Esta cuenta no tiene acceso al panel")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_usuario_personal_puede_abrir_el_panel(self):
        Producto.objects.all().delete()
        usuario = get_user_model().objects.create_user(
            username="mauricio",
            password="prueba-segura-123",
            is_staff=True,
            is_superuser=True,
        )
        self.client.force_login(usuario)

        response = self.client.get(reverse("panel:inicio"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Panel de control")
        self.assertContains(response, "Resumen operativo")
        self.assertContains(response, "Contenido por módulo")
        self.assertContains(response, "dash-sidebar")
        self.assertContains(response, reverse("admin:catalogo_categoria_changelist"))
        self.assertContains(response, reverse("admin:catalogo_producto_changelist"))
        self.assertContains(response, reverse("admin:auth_user_changelist"))
        self.assertContains(response, reverse("panel:documentacion"))
        productos = next(
            item
            for item in response.context["distribucion_contenido"]
            if item["nombre"] == "Productos"
        )
        self.assertEqual(productos["total"], response.context["resumen"]["productos"])
        self.assertEqual(
            response.context["resumen"]["productos_activos_porcentaje"],
            round(
                response.context["resumen"]["productos_activos"]
                * 100
                / response.context["resumen"]["productos"]
            )
            if response.context["resumen"]["productos"]
            else 0,
        )
        self.assertEqual(response.context["resumen"]["productos_activos_porcentaje"], 0)
        self.assertContains(response, 'style="--control-progress: 0%;"')

        respuesta_admin = self.client.get(
            reverse("admin:catalogo_producto_changelist")
        )
        self.assertEqual(respuesta_admin.status_code, 200)
        self.assertContains(respuesta_admin, "admin-panel-built.css")
        self.assertContains(respuesta_admin, 'class="admin-header-icon"')
        self.assertContains(respuesta_admin, "Administración · Estudio")
        self.assertContains(respuesta_admin, reverse("panel:inicio"))

        for ruta_admin in (
            reverse("admin:index"),
            reverse("admin:contacto_mensajecontacto_changelist"),
        ):
            respuesta_modulo = self.client.get(ruta_admin)
            self.assertEqual(respuesta_modulo.status_code, 200)
            self.assertContains(respuesta_modulo, "admin-panel-built.css")
            self.assertContains(respuesta_modulo, "Panel de control")

    def test_dashboard_de_django_admin_muestra_metricas_actividad_y_modulos(self):
        usuario = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="prueba-segura-123",
        )
        self.client.force_login(usuario)
        publicacion = self.crear_publicacion(
            titulo="Entrada para actividad reciente",
            estado=EstadoContenido.PUBLICADO,
        )
        LogEntry.objects.create(
            user=usuario,
            content_type=ContentType.objects.get_for_model(Publicacion),
            object_id=str(publicacion.pk),
            object_repr=publicacion.titulo,
            action_flag=ADDITION,
        )

        response = self.client.get(reverse("admin:index"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Centro de administración")
        self.assertContains(response, "admin-dashboard-metric")
        self.assertContains(response, "Publicaciones publicadas")
        self.assertContains(response, ">1</strong>")
        self.assertContains(response, "Actividad reciente")
        self.assertContains(response, publicacion.titulo)
        self.assertContains(response, "admin-dashboard-module")
        self.assertContains(response, "Distribución por módulo")
        self.assertContains(response, "Salud comercial")
        self.assertContains(response, "Rutas del ecosistema")
        self.assertContains(response, "studio-admin-sidebar")
        self.assertContains(response, "studio-admin-footer")
        self.assertContains(response, reverse("admin:publicaciones_publicacion_add"))
        self.assertContains(response, 'id="nav-sidebar"')
        self.assertContains(response, reverse("panel:inicio"))

    def test_dashboard_admin_limita_metricas_y_modulos_a_permisos_de_usuario(self):
        usuario = get_user_model().objects.create_user(
            username="catalogo",
            password="prueba-segura-123",
            is_staff=True,
        )
        permiso_producto = Permission.objects.get(
            content_type__app_label="catalogo",
            codename="view_producto",
        )
        usuario.user_permissions.add(permiso_producto)
        self.client.force_login(usuario)

        response = self.client.get(reverse("admin:index"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Productos activos")
        self.assertContains(
            response,
            reverse("admin:catalogo_producto_changelist"),
        )
        self.assertNotContains(response, "Solicitudes nuevas")
        self.assertNotContains(
            response,
            reverse("admin:contacto_mensajecontacto_changelist"),
        )

    def test_lista_publicaciones_usa_una_interfaz_editorial_personalizada(self):
        usuario = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="prueba-segura-123",
        )
        self.client.force_login(usuario)
        self.crear_publicacion(titulo="Guía editorial")

        response = self.client.get(
            reverse("admin:publicaciones_publicacion_changelist")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ESTUDIO / CONTENIDO EDITORIAL")
        self.assertContains(response, "Refinar por")
        self.assertContains(response, "Guía editorial")
        self.assertContains(response, "pub-admin-workspace")
        self.assertContains(
            response,
            reverse("admin:publicaciones_publicacion_add"),
        )
        self.assertContains(response, "changelist-form")

    def test_usuario_staff_no_superusuario_accede_al_panel_pero_no_a_usuarios(self):
        usuario = get_user_model().objects.create_user(
            username="editor",
            password="prueba-segura-123",
            is_staff=True,
        )
        self.client.force_login(usuario)

        response = self.client.get(reverse("panel:inicio"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Administrador")
        self.assertNotContains(response, reverse("panel:usuarios"))

    def test_usuario_staff_sin_permisos_recibe_403_en_crud_del_panel(self):
        usuario = get_user_model().objects.create_user(
            username="editor",
            password="prueba-segura-123",
            is_staff=True,
        )
        self.client.force_login(usuario)

        response = self.client.get(reverse("panel:publicaciones"))

        self.assertEqual(response.status_code, 403)

    def test_gestion_de_usuarios_se_filtra_y_requiere_superusuario(self):
        response = self.client.get(reverse("panel:usuarios"))
        self.assertEqual(response.status_code, 302)

        editor = get_user_model().objects.create_user(
            username="editor",
            email="editor@example.com",
            password="prueba-segura-123",
            is_staff=True,
        )
        self.client.force_login(editor)
        response = self.client.get(reverse("panel:usuarios"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("panel:login"), response.url)

        admin = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="prueba-segura-123",
        )
        self.client.force_login(admin)
        response = self.client.get(reverse("panel:usuarios"), {"q": "editor"})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, editor.username)
        self.assertNotContains(
            response,
            reverse("panel:usuario_detalle", args=[admin.pk]),
        )
        self.assertContains(response, reverse("admin:index"))

    def test_panel_usuarios_muestra_indicadores_actividad_y_modulos(self):
        user_model = get_user_model()
        admin = user_model.objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="prueba-segura-123",
        )
        activa = user_model.objects.create_user(
            username="cuenta-activa",
            password="prueba-segura-123",
        )
        user_model.objects.create_user(
            username="cuenta-inactiva",
            password="prueba-segura-123",
            is_active=False,
        )
        user_model.objects.create_user(
            username="personal",
            password="prueba-segura-123",
            is_staff=True,
        )
        LogEntry.objects.create(
            user=admin,
            content_type=ContentType.objects.get_for_model(user_model),
            object_id=str(activa.pk),
            object_repr=activa.username,
            action_flag=ADDITION,
        )
        self.client.force_login(admin)

        response = self.client.get(reverse("panel:usuarios"))

        self.assertEqual(response.status_code, 200)
        metricas = {
            metrica["etiqueta"]: metrica["total"]
            for metrica in response.context["metricas_usuarios"]
        }
        self.assertEqual(
            metricas,
            {
                "Usuarios registrados": 4,
                "Cuentas activas": 3,
                "Administradores": 1,
                "Clientes": 2,
            },
        )
        self.assertEqual(response.context["actividades_recientes"][0]["tipo"], "Creado")
        self.assertEqual(
            response.context["actividades_recientes"][0]["url"],
            reverse("admin:auth_user_change", args=[activa.pk]),
        )
        self.assertContains(response, "Actividad reciente")
        self.assertContains(response, activa.username)
        self.assertContains(
            response,
            reverse("admin:auth_user_change", args=[activa.pk]),
        )
        for ruta in (
            "panel:publicaciones",
            "panel:proyectos",
            "panel:servicios",
            "panel:mensajes_contacto",
            "panel:catalogo_categorias",
            "panel:catalogo_etiquetas",
            "panel:catalogo_recursos",
        ):
            self.assertContains(response, reverse(ruta))

    def test_crear_usuario_asigna_grupo_permiso_y_guarda_contrasena(self):
        admin = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="prueba-segura-123",
        )
        grupo = Group.objects.create(name="Edición")
        permiso = Permission.objects.get(
            content_type__app_label="publicaciones",
            codename="view_publicacion",
        )
        self.client.force_login(admin)

        formulario = self.client.get(reverse("panel:usuario_nuevo"))
        self.assertEqual(formulario.status_code, 200)
        self.assertContains(formulario, 'name="csrfmiddlewaretoken"')
        self.assertNotContains(formulario, 'name="is_superuser"')

        respuesta = self.client.post(
            reverse("panel:usuario_nuevo"),
            {
                "username": "editor",
                "first_name": "Elena",
                "last_name": "Editora",
                "email": "elena@example.com",
                "is_active": "on",
                "groups": [str(grupo.pk)],
                "user_permissions": [str(permiso.pk)],
                "password1": "Unica-Segura-4827!",
                "password2": "Unica-Segura-4827!",
            },
        )
        usuario = get_user_model().objects.get(username="editor")

        self.assertRedirects(
            respuesta,
            reverse("panel:usuario_detalle", args=[usuario.pk]),
        )
        self.assertTrue(usuario.check_password("Unica-Segura-4827!"))
        self.assertIn(grupo, usuario.groups.all())
        self.assertIn(permiso, usuario.user_permissions.all())
        self.assertFalse(usuario.is_superuser)
        self.assertFalse(usuario.is_staff)

        actualizada = self.client.post(
            reverse("panel:usuario_editar", args=[usuario.pk]),
            {
                "username": "editor",
                "first_name": "Elena",
                "last_name": "Editora",
                "email": "elena.actualizada@example.com",
                "is_active": "on",
                "is_staff": "on",
                "groups": [str(grupo.pk)],
                "user_permissions": [str(permiso.pk)],
            },
        )
        self.assertRedirects(
            actualizada,
            reverse("panel:usuario_detalle", args=[usuario.pk]),
        )
        usuario.refresh_from_db()
        self.assertEqual(usuario.email, "elena.actualizada@example.com")
        self.assertTrue(usuario.is_staff)

    def test_grupos_permisos_se_asignan_y_catalogo_se_filtra(self):
        admin = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="prueba-segura-123",
        )
        permiso = Permission.objects.get(
            content_type__app_label="publicaciones",
            codename="view_publicacion",
        )
        self.client.force_login(admin)

        creado = self.client.post(
            reverse("panel:grupo_nuevo"),
            {"name": "Editores", "permissions": [str(permiso.pk)]},
        )
        grupo = Group.objects.get(name="Editores")
        self.assertRedirects(creado, reverse("panel:grupos"))
        self.assertIn(permiso, grupo.permissions.all())

        permiso_adicional = Permission.objects.get(
            content_type__app_label="publicaciones",
            codename="add_publicacion",
        )
        actualizado = self.client.post(
            reverse("panel:grupo_editar", args=[grupo.pk]),
            {
                "name": "Editores principales",
                "permissions": [str(permiso_adicional.pk)],
            },
        )
        self.assertRedirects(actualizado, reverse("panel:grupos"))
        grupo.refresh_from_db()
        self.assertEqual(grupo.name, "Editores principales")
        self.assertEqual(list(grupo.permissions.all()), [permiso_adicional])

        miembros = self.client.get(reverse("panel:grupos"))
        self.assertEqual(miembros.status_code, 200)
        self.assertContains(miembros, "Editores principales")
        self.assertContains(miembros, "Catálogo de permisos")

        catalogo = self.client.get(
            reverse("panel:permisos_catalogo"),
            {"q": "view_publicacion"},
        )
        self.assertEqual(catalogo.status_code, 200)
        self.assertContains(catalogo, permiso.name)
        self.assertContains(catalogo, permiso.codename)
        self.assertNotContains(catalogo, "add_publicacion")

        confirmacion = self.client.get(
            reverse("panel:grupo_eliminar", args=[grupo.pk])
        )
        self.assertEqual(confirmacion.status_code, 200)
        eliminado = self.client.post(
            reverse("panel:grupo_eliminar", args=[grupo.pk])
        )
        self.assertRedirects(eliminado, reverse("panel:grupos"))
        self.assertFalse(Group.objects.filter(pk=grupo.pk).exists())

    def test_cambiar_contrasena_y_eliminar_cuenta_no_superusuario(self):
        admin = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="prueba-segura-123",
        )
        usuario = get_user_model().objects.create_user(
            username="cuenta",
            password="Contrasena-Inicial-4827!",
        )
        self.client.force_login(admin)

        cambiar = self.client.post(
            reverse("panel:usuario_contrasena", args=[usuario.pk]),
            {
                "new_password1": "Nueva-Segura-4827!",
                "new_password2": "Nueva-Segura-4827!",
            },
        )
        self.assertRedirects(
            cambiar,
            reverse("panel:usuario_detalle", args=[usuario.pk]),
        )
        usuario.refresh_from_db()
        self.assertTrue(usuario.check_password("Nueva-Segura-4827!"))

        confirmar = self.client.get(
            reverse("panel:usuario_eliminar", args=[usuario.pk])
        )
        self.assertEqual(confirmar.status_code, 200)
        self.assertTrue(get_user_model().objects.filter(pk=usuario.pk).exists())
        eliminado = self.client.post(
            reverse("panel:usuario_eliminar", args=[usuario.pk])
        )
        self.assertRedirects(eliminado, reverse("panel:usuarios"))
        self.assertFalse(get_user_model().objects.filter(pk=usuario.pk).exists())

    def test_interfaz_personal_no_permite_editar_ni_eliminar_superusuarios(self):
        admin = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="prueba-segura-123",
        )
        with self.assertRaises(ValidationError):
            get_user_model().objects.create_superuser(
                username="colega",
                email="colega@example.com",
                password="prueba-segura-123",
            )
        self.client.force_login(admin)

        for nombre_url in (
            "panel:usuario_editar",
            "panel:usuario_eliminar",
            "panel:usuario_contrasena",
        ):
            respuesta = self.client.get(reverse(nombre_url, args=[admin.pk]))
            self.assertEqual(respuesta.status_code, 404)

        detalle = self.client.get(reverse("panel:usuario_detalle", args=[admin.pk]))
        self.assertEqual(detalle.status_code, 200)
        self.assertContains(detalle, reverse("admin:auth_user_change", args=[admin.pk]))

    def test_creacion_de_usuario_requiere_csrf(self):
        admin = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="prueba-segura-123",
        )
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(admin)

        respuesta = cliente.post(
            reverse("panel:usuario_nuevo"),
            {"username": "sin-csrf"},
        )

        self.assertEqual(respuesta.status_code, 403)
        self.assertFalse(get_user_model().objects.filter(username="sin-csrf").exists())

    def test_crud_de_publicaciones_filtra_y_cubre_operaciones_principales(self):
        usuario = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="prueba-segura-123",
        )
        self.client.force_login(usuario)

        nueva = self.client.get(reverse("panel:publicacion_nueva"))
        self.assertEqual(nueva.status_code, 200)
        self.assertContains(nueva, 'name="csrfmiddlewaretoken"')
        self.assertContains(nueva, "Crear publicación")

        datos = {
            "titulo": "Revista de administración",
            "slug": "revista-de-administracion",
            "tipo": Publicacion.Tipo.REVISTA,
            "numero": "12",
            "resumen": "Edición sobre gestión de contenido",
            "descripcion": "Artículos y prácticas de operación.",
            "estado": EstadoContenido.BORRADOR,
        }
        creada = self.client.post(reverse("panel:publicacion_nueva"), datos)
        publicacion = Publicacion.objects.get(slug=datos["slug"])
        self.assertRedirects(
            creada,
            reverse("panel:publicacion_detalle", args=[publicacion.pk]),
        )

        listado = self.client.get(
            reverse("panel:publicaciones"),
            {"q": "administración", "tipo": Publicacion.Tipo.REVISTA},
        )
        self.assertContains(listado, publicacion.titulo)
        self.assertContains(listado, "Revista")

        estado_invalido = self.client.post(
            reverse("panel:publicacion_estado", args=[publicacion.pk]),
            {"estado": "desconocido"},
        )
        self.assertEqual(estado_invalido.status_code, 403)

        datos["titulo"] = "Revista de operaciones"
        datos["slug"] = "revista-de-operaciones"
        editada = self.client.post(
            reverse("panel:publicacion_editar", args=[publicacion.pk]),
            datos,
        )
        self.assertRedirects(
            editada,
            reverse("panel:publicacion_detalle", args=[publicacion.pk]),
        )
        publicacion.refresh_from_db()
        self.assertEqual(publicacion.titulo, "Revista de operaciones")

        cambio_estado = self.client.post(
            reverse("panel:publicacion_estado", args=[publicacion.pk]),
            {"estado": EstadoContenido.PUBLICADO},
        )
        self.assertRedirects(
            cambio_estado,
            reverse("panel:publicacion_detalle", args=[publicacion.pk]),
        )
        publicacion.refresh_from_db()
        self.assertEqual(publicacion.estado, EstadoContenido.PUBLICADO)
        self.assertIsNotNone(publicacion.fecha_publicacion)

        archivar = self.client.post(
            reverse("panel:publicacion_estado", args=[publicacion.pk]),
            {"estado": EstadoContenido.ARCHIVADO},
        )
        self.assertEqual(archivar.status_code, 302)
        publicacion.refresh_from_db()
        self.assertEqual(publicacion.estado, EstadoContenido.ARCHIVADO)

        confirmacion = self.client.get(
            reverse("panel:publicacion_eliminar", args=[publicacion.pk])
        )
        self.assertEqual(confirmacion.status_code, 200)
        self.assertContains(confirmacion, "Esta publicación se eliminará")
        self.assertTrue(Publicacion.objects.filter(pk=publicacion.pk).exists())

        borrada = self.client.post(
            reverse("panel:publicacion_eliminar", args=[publicacion.pk])
        )
        self.assertRedirects(borrada, reverse("panel:publicaciones"))
        self.assertFalse(Publicacion.objects.filter(pk=publicacion.pk).exists())

    def test_crud_de_publicaciones_rechaza_post_sin_csrf(self):
        usuario = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="prueba-segura-123",
        )
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(usuario)

        response = cliente.post(
            reverse("panel:publicacion_nueva"),
            {
                "titulo": "Publicación sin CSRF",
                "descripcion": "No debe guardarse",
                "estado": EstadoContenido.BORRADOR,
            },
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(Publicacion.objects.filter(titulo="Publicación sin CSRF").exists())

    def test_proyectos_y_servicios_reutilizan_el_ciclo_editorial_del_panel(self):
        usuario = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="prueba-segura-123",
        )
        self.client.force_login(usuario)

        response = self.client.get(reverse("panel:proyectos"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Aún no hay proyectos")
        formulario_proyecto = self.client.get(reverse("panel:proyecto_nuevo"))
        self.assertEqual(formulario_proyecto.status_code, 200)
        self.assertContains(formulario_proyecto, "Crear proyecto")
        respuesta_creacion_proyecto = self.client.post(
            reverse("panel:proyecto_nuevo"),
            {
                "titulo": "Sistema de inventario",
                "slug": "sistema-de-inventario",
                "resumen": "Control de operación",
                "descripcion": "Proyecto de operación.",
                "estado": EstadoContenido.BORRADOR,
                "enlace": "",
                "repositorio": "",
            },
        )
        proyecto = Proyecto.objects.get(slug="sistema-de-inventario")
        self.assertRedirects(
            respuesta_creacion_proyecto,
            reverse("panel:proyecto_detalle", args=[proyecto.pk]),
        )
        detalle_proyecto = self.client.get(
            reverse("panel:proyecto_detalle", args=[proyecto.pk])
        )
        self.assertEqual(detalle_proyecto.status_code, 200)
        self.assertContains(detalle_proyecto, "Publicar")

        publicar_proyecto = self.client.post(
            reverse("panel:proyecto_estado", args=[proyecto.pk]),
            {"estado": EstadoContenido.PUBLICADO},
        )
        self.assertRedirects(
            publicar_proyecto,
            reverse("panel:proyecto_detalle", args=[proyecto.pk]),
        )
        proyecto.refresh_from_db()
        self.assertEqual(proyecto.estado, EstadoContenido.PUBLICADO)

        formulario_servicio = self.client.get(reverse("panel:servicio_nuevo"))
        self.assertEqual(formulario_servicio.status_code, 200)
        self.assertContains(formulario_servicio, "modalidad")
        respuesta_creacion_servicio = self.client.post(
            reverse("panel:servicio_nuevo"),
            {
                "titulo": "Consultoría",
                "slug": "consultoria",
                "resumen": "Acompañamiento técnico",
                "descripcion": "Servicio de consultoría.",
                "estado": EstadoContenido.BORRADOR,
                "modalidad": "remoto",
            },
        )
        servicio = Servicio.objects.get(slug="consultoria")
        self.assertRedirects(
            respuesta_creacion_servicio,
            reverse("panel:servicio_detalle", args=[servicio.pk]),
        )
        detalle_servicio = self.client.get(
            reverse("panel:servicio_detalle", args=[servicio.pk])
        )
        self.assertEqual(detalle_servicio.status_code, 200)
        self.assertContains(detalle_servicio, "Publicar")

    def test_categoria_y_producto_tienen_pantallas_y_acciones_protegidas(self):
        usuario = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="prueba-segura-123",
        )
        self.client.force_login(usuario)

        listado = self.client.get(reverse("panel:catalogo_categorias"))
        self.assertEqual(listado.status_code, 200)
        self.assertContains(listado, "Desarrollo")

        categoria = self.client.post(
            reverse("panel:catalogo_categoria_nuevo"),
            {
                "nombre": "Editorial",
                "slug": "editorial",
                "descripcion": "Contenido del estudio",
            },
        )
        objeto_categoria = Categoria.objects.get(slug="editorial")
        self.assertRedirects(
            categoria,
            reverse("panel:catalogo_categoria_detalle", args=[objeto_categoria.pk]),
        )
        detalle_categoria = self.client.get(
            reverse("panel:catalogo_categoria_detalle", args=[objeto_categoria.pk])
        )
        self.assertContains(detalle_categoria, "Contenido del estudio")
        editar_categoria = self.client.post(
            reverse("panel:catalogo_categoria_editar", args=[objeto_categoria.pk]),
            {
                "nombre": "Editorial",
                "slug": "editorial",
                "descripcion": "Edición y revista",
            },
        )
        self.assertEqual(editar_categoria.status_code, 302)
        objeto_categoria.refresh_from_db()
        self.assertEqual(objeto_categoria.descripcion, "Edición y revista")

        producto = self.client.post(
            reverse("panel:catalogo_producto_nuevo"),
            {
                "nombre": "Sistema editorial",
                "slug": "sistema-editorial",
                "categoria": str(objeto_categoria.pk),
                "resumen": "Gestión de artículos y revistas",
                "descripcion": "Solución para publicación digital.",
                "estilo": Producto.Estilo.DIGITAL,
                "destacado": "on",
                "activo": "on",
                "orden": "1",
            },
        )
        objeto_producto = Producto.objects.get(slug="sistema-editorial")
        self.assertEqual(producto.status_code, 302)
        detalle_producto = self.client.get(
            reverse("panel:catalogo_producto_detalle", args=[objeto_producto.pk])
        )
        self.assertEqual(detalle_producto.status_code, 200)
        self.assertContains(detalle_producto, "Activo")
        filtros_producto = self.client.get(
            reverse("panel:catalogo_productos"),
            {
                "q": "editorial",
                "estado": "activo",
                "categoria": objeto_categoria.slug,
                "estilo": Producto.Estilo.DIGITAL,
            },
        )
        self.assertContains(filtros_producto, objeto_producto.nombre)
        archivar_producto = self.client.post(
            reverse("panel:catalogo_producto_estado", args=[objeto_producto.pk]),
            {"activo": "false"},
        )
        self.assertEqual(archivar_producto.status_code, 302)
        objeto_producto.refresh_from_db()
        self.assertFalse(objeto_producto.activo)
        productos_archivados = self.client.get(
            reverse("panel:catalogo_productos"),
            {"estado": "archivado"},
        )
        self.assertContains(productos_archivados, objeto_producto.nombre)

        confirmar = self.client.get(
            reverse("panel:catalogo_categoria_eliminar", args=[objeto_categoria.pk])
        )
        self.assertEqual(confirmar.status_code, 200)
        self.assertTrue(Categoria.objects.filter(pk=objeto_categoria.pk).exists())
        eliminar = self.client.post(
            reverse("panel:catalogo_categoria_eliminar", args=[objeto_categoria.pk])
        )
        self.assertEqual(eliminar.status_code, 302)
        self.assertFalse(Categoria.objects.filter(pk=objeto_categoria.pk).exists())

    def test_recursos_y_etiquetas_se_muestran_en_el_panel(self):
        usuario = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="prueba-segura-123",
        )
        self.client.force_login(usuario)

        etiquetas = self.client.get(reverse("panel:catalogo_etiquetas"))
        self.assertEqual(etiquetas.status_code, 200)
        self.assertContains(etiquetas, "Django")

        with TemporaryDirectory() as carpeta_medios:
            with override_settings(MEDIA_ROOT=carpeta_medios):
                response = self.client.post(
                    reverse("panel:catalogo_recurso_nuevo"),
                    {
                        "nombre": "Portada del número",
                        "archivo": SimpleUploadedFile(
                            "portada.jpg",
                            b"contenido de imagen",
                            content_type="image/jpeg",
                        ),
                        "texto_alternativo": "Portada editorial",
                        "publicado": "on",
                        "destacado": "on",
                        "orden": "0",
                    },
                )
                recurso = Recurso.objects.get(nombre="Portada del número")
                self.assertEqual(response.status_code, 302)
                self.assertEqual(recurso.subido_por, usuario)
                detalle = self.client.get(
                    reverse("panel:catalogo_recurso_detalle", args=[recurso.pk])
                )
                self.assertEqual(detalle.status_code, 200)
                self.assertContains(detalle, "Portada editorial")
                archivar = self.client.post(
                    reverse("panel:catalogo_recurso_estado", args=[recurso.pk]),
                    {"activo": "false"},
                )
                self.assertEqual(archivar.status_code, 302)
                recurso.refresh_from_db()
                self.assertFalse(recurso.publicado)

    def test_mensajes_de_contacto_se_consultan_actualizan_y_eliminan(self):
        usuario = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="prueba-segura-123",
        )
        self.client.force_login(usuario)
        mensaje = MensajeContacto.objects.create(
            nombre="Ana",
            correo="ana@example.com",
            asunto="Consulta de proyecto",
            mensaje="Necesito una propuesta para una revista.",
        )

        listado = self.client.get(reverse("panel:mensajes_contacto"))
        self.assertEqual(listado.status_code, 200)
        self.assertContains(listado, "Consulta de proyecto")
        detalle = self.client.get(
            reverse("panel:mensaje_contacto_detalle", args=[mensaje.pk])
        )
        self.assertEqual(detalle.status_code, 200)
        self.assertContains(detalle, "Necesito una propuesta")

        cambiar_estado = self.client.post(
            reverse("panel:mensaje_contacto_estado", args=[mensaje.pk]),
            {"estado": MensajeContacto.Estado.RESPONDIDO},
        )
        self.assertRedirects(
            cambiar_estado,
            reverse("panel:mensaje_contacto_detalle", args=[mensaje.pk]),
        )
        mensaje.refresh_from_db()
        self.assertEqual(mensaje.estado, MensajeContacto.Estado.RESPONDIDO)

        confirmar = self.client.get(
            reverse("panel:mensaje_contacto_eliminar", args=[mensaje.pk])
        )
        self.assertEqual(confirmar.status_code, 200)
        self.assertTrue(MensajeContacto.objects.filter(pk=mensaje.pk).exists())
        eliminar = self.client.post(
            reverse("panel:mensaje_contacto_eliminar", args=[mensaje.pk])
        )
        self.assertRedirects(eliminar, reverse("panel:mensajes_contacto"))
        self.assertFalse(MensajeContacto.objects.filter(pk=mensaje.pk).exists())

    def test_documentacion_privada_requiere_superusuario(self):
        response = self.client.get(reverse("panel:documentacion"))
        self.assertEqual(response.status_code, 302)

        usuario = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="prueba-segura-123",
        )
        self.client.force_login(usuario)
        response = self.client.get(reverse("panel:documentacion"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Guías del sistema")
        self.assertContains(response, "Cargar imágenes, videos y audio")

    def test_formulario_contacto_guarda_mensaje_valido(self):
        response = self.client.post(
            reverse("contacto:formulario"),
            {
                "nombre": "Ana",
                "correo": "ana@example.com",
                "asunto": "Consulta",
                "mensaje": "Quisiera conversar sobre un proyecto.",
                "sitio_web": "",
            },
        )

        self.assertRedirects(response, reverse("contacto:formulario"))
        self.assertEqual(MensajeContacto.objects.count(), 1)

    def test_formulario_contacto_rechaza_honeypot(self):
        response = self.client.post(
            reverse("contacto:formulario"),
            {
                "nombre": "Bot",
                "correo": "bot@example.com",
                "asunto": "Spam",
                "mensaje": "Mensaje no deseado",
                "sitio_web": "https://spam.example",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(MensajeContacto.objects.count(), 0)

    def test_formulario_contacto_requiere_csrf(self):
        cliente = Client(enforce_csrf_checks=True)
        response = cliente.post(
            reverse("contacto:formulario"),
            {
                "nombre": "Ana",
                "correo": "ana@example.com",
                "asunto": "Consulta",
                "mensaje": "Mensaje",
            },
        )

        self.assertEqual(response.status_code, 403)

    def test_recurso_rechaza_extensiones_no_permitidas(self):
        recurso = Recurso(
            nombre="Archivo ejecutable",
            archivo=SimpleUploadedFile("contenido.html", b"<h1>no</h1>"),
        )

        with self.assertRaises(ValidationError):
            recurso.full_clean()

    def test_catalogo_presenta_soluciones_y_filtra_por_categoria(self):
        response = self.client.get(
            reverse("catalogo:lista"),
            {"categoria": "packaging"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Packaging system + dieline")
        self.assertNotContains(response, "ERP, CRM &amp; automatizaciones")
        self.assertContains(response, "data-cart-add")

    def test_detalle_producto_incluye_migas_y_accion_para_seleccion(self):
        producto = Producto.objects.get(slug="packaging-system-dieline")

        response = self.client.get(producto.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "aria-label=\"Migas de pan\"")
        self.assertContains(response, "data-testid=\"sticky-add-to-cart\"")
        self.assertContains(response, "$450.00 USD")

    def test_producto_inactivo_no_se_muestra_en_la_tienda(self):
        producto = Producto.objects.get(slug="packaging-system-dieline")
        producto.activo = False
        producto.save(update_fields=["activo", "actualizado"])

        response = self.client.get(reverse("catalogo:lista"))
        detail_response = self.client.get(producto.get_absolute_url())

        self.assertNotContains(response, producto.nombre)
        self.assertEqual(detail_response.status_code, 404)

    def test_borrar_recurso_elimina_archivo_huerfano_al_confirmar(self):
        with TemporaryDirectory() as carpeta_medios:
            with override_settings(MEDIA_ROOT=carpeta_medios):
                recurso = Recurso.objects.create(
                    nombre="Documento",
                    archivo=ContentFile(b"contenido pdf", name="guia.pdf"),
                )
                ruta_archivo = Path(recurso.archivo.path)

                with self.captureOnCommitCallbacks(execute=True):
                    recurso.delete()

                self.assertFalse(ruta_archivo.exists())

    def test_endpoints_operativos_y_seo_responden(self):
        robots = self.client.get(reverse("robots"))
        health = self.client.get(reverse("healthcheck"))
        sitemap = self.client.get(reverse("django_sitemap"))
        home = self.client.get(reverse("inicio:principal"))

        self.assertEqual(robots.status_code, 200)
        self.assertContains(robots, "Sitemap: https://impulsodigital.com.de/sitemap.xml")
        self.assertContains(robots, "Disallow: /cuenta/")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json(), {"status": "ok"})
        self.assertEqual(sitemap.status_code, 200)
        self.assertContains(sitemap, "<urlset")
        self.assertContains(sitemap, "/catalogo/")
        self.assertContains(home, '<link rel="canonical" href="https://impulsodigital.com.de/">')
        self.assertContains(home, 'application/ld+json')
        self.assertContains(home, 'property="og:title"')

    def test_galeria_publica_separa_recursos_y_no_expone_borradores(self):
        with TemporaryDirectory() as carpeta_medios:
            with override_settings(MEDIA_ROOT=carpeta_medios):
                Recurso.objects.create(
                    nombre="Imagen publicada",
                    archivo=ContentFile(b"imagen", name="publicada.jpg"),
                    publicado=True,
                )
                Recurso.objects.create(
                    nombre="Imagen privada",
                    archivo=ContentFile(b"imagen", name="privada.jpg"),
                    publicado=False,
                )

                response = self.client.get(
                    reverse("catalogo:galeria"),
                    {"tipo": "imagenes"},
                )

                self.assertContains(response, "Imagen publicada")
                self.assertNotContains(response, "Imagen privada")

    def test_agente_recomienda_productos_y_valida_consulta(self):
        producto = Producto.objects.get(slug="packaging-system-dieline")

        response = self.client.post(
            reverse("catalogo:agente_chat"),
            data={
                "mensaje": "Necesito packaging",
                "seleccion": [],
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(producto.nombre, str(response.json()["productos"]))
        self.assertIn("respuesta", response.json())

        vacia = self.client.post(
            reverse("catalogo:agente_chat"),
            data={"mensaje": ""},
            content_type="application/json",
        )
        self.assertEqual(vacia.status_code, 400)

        formato_invalido = self.client.post(
            reverse("catalogo:agente_chat"),
            data="[]",
            content_type="application/json",
        )
        self.assertEqual(formato_invalido.status_code, 400)

    def test_no_expone_detalles_con_fecha_futura(self):
        fecha_futura = timezone.now() + timedelta(days=2)
        publicacion = Publicacion.objects.create(
            titulo="Publicación futura",
            descripcion="Contenido programado",
            estado=EstadoContenido.PUBLICADO,
            fecha_publicacion=fecha_futura,
        )
        proyecto = Proyecto.objects.create(
            titulo="Proyecto futuro",
            descripcion="Proyecto programado",
            estado=EstadoContenido.PUBLICADO,
            fecha_publicacion=fecha_futura,
        )
        servicio = Servicio.objects.create(
            titulo="Servicio futuro",
            descripcion="Servicio programado",
            estado=EstadoContenido.PUBLICADO,
            fecha_publicacion=fecha_futura,
        )

        for objeto in (publicacion, proyecto, servicio):
            response = self.client.get(objeto.get_absolute_url())
            self.assertEqual(response.status_code, 404)

    def test_slug_unico_evita_colisiones_en_modelos(self):
        cat_uno = Categoria.objects.create(nombre="Diseño Web")
        cat_dos = Categoria.objects.create(nombre="Diseño Web!")
        pub_uno = Publicacion.objects.create(
            titulo="Guía Práctica",
            descripcion="Primera",
        )
        pub_dos = Publicacion.objects.create(
            titulo="Guía Práctica!",
            descripcion="Segunda",
        )

        self.assertEqual(cat_uno.slug, "diseno-web")
        self.assertEqual(cat_dos.slug, "diseno-web-2")
        self.assertEqual(pub_uno.slug, "guia-practica")
        self.assertEqual(pub_dos.slug, "guia-practica-2")

    def test_panel_renderiza_clase_is_control_panel_separada(self):
        usuario = get_user_model().objects.create_superuser(
            username="admin_panel",
            email="admin_panel@example.com",
            password="prueba-segura-123",
        )
        self.client.force_login(usuario)

        response = self.client.get(reverse("panel:inicio"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="min-h-screen antialiased is-control-panel"')

    def test_galeria_renderiza_pdf_como_documento_y_no_como_imagen(self):
        with TemporaryDirectory() as carpeta_medios:
            with override_settings(MEDIA_ROOT=carpeta_medios):
                recurso = Recurso.objects.create(
                    nombre="Ficha técnica PDF",
                    archivo=ContentFile(b"%PDF-1.4", name="ficha.pdf"),
                    publicado=True,
                )

                response = self.client.get(reverse("catalogo:galeria"))

                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "Abrir documento")
                self.assertNotContains(response, f'<img src="{recurso.archivo.url}"')

    def test_panel_documentacion_y_cierre_de_sesion(self):
        usuario = get_user_model().objects.create_superuser(
            username="admin_sesion",
            email="admin_sesion@example.com",
            password="prueba-segura-123",
        )
        self.client.force_login(usuario)

        doc = self.client.get(reverse("panel:documentacion"))
        self.assertEqual(doc.status_code, 200)
        self.assertContains(doc, 'class="min-h-screen antialiased is-control-panel"')
        self.assertContains(doc, reverse("panel:logout"))
        self.assertContains(doc, "Cerrar sesión")

        cierre = self.client.post(reverse("panel:logout"))
        self.assertRedirects(cierre, reverse("panel:login"))
        panel_sin_sesion = self.client.get(reverse("panel:inicio"))
        self.assertEqual(panel_sin_sesion.status_code, 302)

    def test_cierre_de_sesion_del_admin_redirige_al_login_del_panel(self):
        usuario = get_user_model().objects.create_superuser(
            username="admin_logout",
            email="admin_logout@example.com",
            password="prueba-segura-123",
        )
        self.client.force_login(usuario)

        cierre = self.client.post(reverse("admin:logout"))

        self.assertRedirects(cierre, reverse("panel:login"))
        admin_sin_sesion = self.client.get(reverse("admin:index"))
        self.assertEqual(admin_sin_sesion.status_code, 302)

    def test_barra_fija_detalle_producto_queda_dentro_de_product_card(self):
        producto = Producto.objects.get(slug="packaging-system-dieline")
        response = self.client.get(producto.get_absolute_url())
        html = response.content.decode("utf-8")

        self.assertEqual(response.status_code, 200)
        inicio_card = html.index("data-product-card")
        inicio_sticky = html.index('class="sticky-buy-bar"')
        cierre_section = html.index("</section>", inicio_card)
        self.assertLess(inicio_card, inicio_sticky)
        self.assertLess(inicio_sticky, cierre_section)

    def test_permisos_de_rutas_catalogo_del_panel_son_validos(self):
        from django.urls import get_resolver

        permisos_validos = {
            f"{p.content_type.app_label}.{p.codename}"
            for p in Permission.objects.select_related("content_type")
        }
        invalidos = []

        def recorrer(patrones):
            for patron in patrones:
                if hasattr(patron, "url_patterns"):
                    recorrer(patron.url_patterns)
                else:
                    callback = getattr(patron, "callback", None)
                    initkwargs = getattr(callback, "view_initkwargs", {}) or {}
                    permiso = initkwargs.get("permission_required")
                    if isinstance(permiso, str) and permiso not in permisos_validos:
                        invalidos.append((patron.name, permiso))

        recorrer(get_resolver().url_patterns)
        self.assertEqual(invalidos, [])

    def test_agente_chat_rechaza_bytes_utf8_invalidos_con_400(self):
        response = self.client.post(
            reverse("catalogo:agente_chat"),
            data=b"\x80\x81",
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_panel_catalogo_muestra_estado_legible_y_orden_cero(self):
        usuario = get_user_model().objects.create_superuser(
            username="admin_cat",
            email="admin_cat@example.com",
            password="prueba-segura-123",
        )
        self.client.force_login(usuario)
        producto = Producto.objects.create(
            nombre="Solución orden cero",
            resumen="Resumen de prueba",
            descripcion="Descripción de prueba",
            orden=0,
            activo=True,
        )

        detalle = self.client.get(
            reverse("panel:catalogo_producto_detalle", args=[producto.pk])
        )
        self.assertEqual(detalle.status_code, 200)
        self.assertEqual(detalle.context["estado_registro"], "Activo")
        self.assertContains(detalle, '<span class="panel-status">Activo</span>')
        orden_detalle = next(
            item["valor"]
            for item in detalle.context["detalles"]
            if item["etiqueta"] == "Orden"
        )
        self.assertEqual(orden_detalle, 0)

        lista = self.client.get(reverse("panel:catalogo_productos"), {"q": "orden cero"})
        self.assertEqual(lista.context["filas"][0]["celdas"][-1], 0)

    def test_panel_documentacion_incluye_contador_y_panel_no_duplica_mensajes(self):
        usuario = get_user_model().objects.create_superuser(
            username="admin_doc",
            email="admin_doc@example.com",
            password="prueba-segura-123",
        )
        MensajeContacto.objects.create(
            nombre="Cliente",
            correo="cliente@example.com",
            asunto="Consulta",
            mensaje="Hola",
        )
        self.client.force_login(usuario)

        doc = self.client.get(reverse("panel:documentacion"))
        self.assertEqual(doc.status_code, 200)
        self.assertEqual(doc.context["panel_mensajes_pendientes"], 1)

        creacion = self.client.post(
            reverse("panel:catalogo_etiqueta_nuevo"),
            {"nombre": "Etiqueta sin duplicar"},
            follow=True,
        )
        self.assertEqual(creacion.status_code, 200)
        self.assertContains(creacion, 'class="panel-message-stack"')
        self.assertNotContains(creacion, 'class="container message-stack"')
        self.assertNotContains(creacion, "data-form-success")

    def test_admin_oculta_panel_y_creacion_para_staff_sin_permisos(self):
        staff = get_user_model().objects.create_user(
            username="lector_pub",
            password="prueba-segura-123",
            is_staff=True,
        )
        permiso_ver = Permission.objects.get(
            content_type__app_label="publicaciones",
            codename="view_publicacion",
        )
        staff.user_permissions.add(permiso_ver)
        self.client.force_login(staff)

        index_resp = self.client.get(reverse("admin:index"))
        self.assertEqual(index_resp.status_code, 200)
        self.assertNotContains(index_resp, reverse("panel:inicio"))

        lista_resp = self.client.get(
            reverse("admin:publicaciones_publicacion_changelist")
        )
        self.assertEqual(lista_resp.status_code, 200)
        self.assertNotContains(
            lista_resp,
            reverse("admin:publicaciones_publicacion_add"),
        )

    def test_catalogo_conserva_categoria_al_buscar_y_panel_muestra_detalle_extendido(self):
        cat_resp = self.client.get(reverse("catalogo:lista"), {"categoria": "packaging"})
        self.assertEqual(cat_resp.status_code, 200)
        self.assertContains(
            cat_resp,
            '<input type="hidden" name="categoria" value="packaging">',
        )

        usuario = get_user_model().objects.create_superuser(
            username="admin_det",
            email="admin_det@example.com",
            password="prueba-segura-123",
        )
        self.client.force_login(usuario)
        proyecto = Proyecto.objects.create(
            titulo="Proyecto con enlace",
            descripcion="Detalle técnico",
            enlace="https://example.com/demo",
            repositorio="https://example.com/repo",
            destacado=True,
        )
        servicio = Servicio.objects.create(
            titulo="Servicio híbrido",
            descripcion="Acompañamiento",
            modalidad="hibrido",
        )

        det_proy = self.client.get(
            reverse("panel:proyecto_detalle", args=[proyecto.pk])
        )
        self.assertContains(det_proy, "https://example.com/demo")
        self.assertContains(det_proy, "https://example.com/repo")

        det_serv = self.client.get(
            reverse("panel:servicio_detalle", args=[servicio.pk])
        )
        self.assertContains(det_serv, "Híbrido")

    def test_recurso_rechaza_archivos_que_superan_tamano_maximo(self):
        recurso = Recurso(
            nombre="Imagen demasiado grande",
            archivo=SimpleUploadedFile(
                "gigante.png",
                b"x" * (Recurso.MAX_BYTES_IMAGEN_DOC + 1),
            ),
        )
        with self.assertRaises(ValidationError) as ctx:
            recurso.full_clean()
        self.assertIn("archivo", ctx.exception.message_dict)

    def test_reemplazar_archivo_en_recurso_elimina_archivo_anterior_huerfano(self):
        with TemporaryDirectory() as carpeta_medios:
            with override_settings(MEDIA_ROOT=carpeta_medios):
                with self.captureOnCommitCallbacks(execute=True):
                    recurso = Recurso.objects.create(
                        nombre="Banner",
                        archivo=ContentFile(b"v1", name="banner_v1.png"),
                    )
                ruta_anterior = Path(recurso.archivo.path)
                self.assertTrue(ruta_anterior.exists())

                with self.captureOnCommitCallbacks(execute=True):
                    recurso.archivo = ContentFile(b"v2", name="banner_v2.png")
                    recurso.save()

                self.assertFalse(ruta_anterior.exists())
                self.assertTrue(Path(recurso.archivo.path).exists())

    def test_producto_evita_slugs_reservados_del_catalogo(self):
        producto_auto = Producto.objects.create(
            nombre="Galeria",
            resumen="Resumen",
            descripcion="Descripción",
        )
        self.assertNotIn(producto_auto.slug, Producto.SLUGS_RESERVADOS)

        producto_manual = Producto(
            nombre="Otro",
            slug="agente",
            resumen="Resumen",
            descripcion="Descripción",
        )
        with self.assertRaises(ValidationError) as ctx:
            producto_manual.full_clean()
        self.assertIn("slug", ctx.exception.message_dict)

    def test_arquitectura_tres_roles_superusuario_unico_admin_y_cliente(self):
        from aplicaciones.usuarios.models import PerfilUsuario

        user_model = get_user_model()
        root = user_model.objects.create_superuser(
            username="root_unico",
            email="root@example.com",
            password="RootPassword!2026",
        )
        self.assertEqual(root.perfil.rol, PerfilUsuario.Rol.SUPERUSUARIO)

        # No se puede crear un segundo superusuario root ni promover un admin a root
        with self.assertRaises(ValidationError):
            user_model.objects.create_superuser(
                username="otro_root",
                email="root2@example.com",
                password="RootPassword!2026",
            )

        delegado = user_model.objects.create_user(
            username="admin_catalogo",
            email="admin.cat@example.com",
            password="AdminPassword!2026",
            is_staff=True,
        )
        self.assertEqual(delegado.perfil.rol, PerfilUsuario.Rol.ADMINISTRADOR)

        delegado.is_superuser = True
        with self.assertRaises(ValidationError):
            delegado.save()
        delegado.refresh_from_db()
        self.assertFalse(delegado.is_superuser)

        perm_pub = Permission.objects.get(
            content_type__app_label="publicaciones",
            codename="view_publicacion",
        )
        delegado.user_permissions.add(perm_pub)

        # El administrador delegado inicia sesión en /panel/, entra a su módulo y no a otros ni a seguridad
        login_resp = self.client.post(
            reverse("panel:login"),
            {"username": "admin_catalogo", "password": "AdminPassword!2026"},
        )
        self.assertRedirects(login_resp, reverse("panel:inicio"))
        self.assertEqual(self.client.get(reverse("panel:publicaciones")).status_code, 200)
        self.assertEqual(self.client.get(reverse("panel:proyectos")).status_code, 403)
        self.assertEqual(self.client.get(reverse("panel:usuarios")).status_code, 302)
        self.assertEqual(self.client.get(reverse("panel:grupos")).status_code, 302)

        # Registro público de un Cliente con canales de contacto
        self.client.logout()
        reg_resp = self.client.post(
            reverse("usuarios:registro"),
            {
                "username": "cliente_nuevo",
                "first_name": "Ana",
                "last_name": "Pérez",
                "email": "ana@cliente.com",
                "empresa": "Café Sur",
                "telefono_whatsapp": "+584121234567",
                "red_social": "@cafesur",
                "canal_preferido": PerfilUsuario.CanalContacto.WHATSAPP,
                "password1": "ClienteSeguro!2026",
                "password2": "ClienteSeguro!2026",
            },
        )
        self.assertRedirects(reg_resp, reverse("usuarios:espacio"))
        cliente = user_model.objects.get(username="cliente_nuevo")
        self.assertFalse(cliente.is_staff)
        self.assertFalse(cliente.is_superuser)
        self.assertEqual(cliente.perfil.rol, PerfilUsuario.Rol.CLIENTE)
        self.assertEqual(cliente.perfil.telefono_whatsapp, "+584121234567")

        # El cliente no entra al panel ni al admin, pero sí a /cuenta/ y precarga /contacto/
        self.assertEqual(self.client.get(reverse("panel:inicio")).status_code, 302)
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 302)
        contacto_resp = self.client.get(reverse("contacto:formulario"))
        self.assertContains(contacto_resp, "ana@cliente.com")
        self.assertContains(contacto_resp, "Ana Pérez")

        # Actualización de perfil de cliente
        perfil_resp = self.client.post(
            reverse("usuarios:perfil"),
            {
                "first_name": "Ana María",
                "last_name": "Pérez",
                "email": "ana@cliente.com",
                "empresa": "Café Sur CA",
                "telefono_whatsapp": "+584129999999",
                "red_social": "@cafesur.ve",
                "canal_preferido": PerfilUsuario.CanalContacto.RED_SOCIAL,
            },
        )
        self.assertRedirects(perfil_resp, reverse("usuarios:espacio"))
        cliente.perfil.refresh_from_db()
        self.assertEqual(cliente.perfil.empresa, "Café Sur CA")
        self.assertEqual(cliente.perfil.canal_preferido, PerfilUsuario.CanalContacto.RED_SOCIAL)

    def test_plataforma_mensajeria_bidireccional_y_canales_cliente_panel(self):
        from django.core import mail
        from django.test import override_settings
        from aplicaciones.contacto.models import MensajeContacto, RespuestaMensaje

        user_model = get_user_model()
        producto = Producto.objects.create(
            nombre="Sistema POS Pro",
            resumen="Punto de venta e inventario",
            descripcion="Control diario conectado",
            activo=True,
        )
        cliente_a = user_model.objects.create_user(
            username="cliente_msg_a",
            email="cliente.a@example.com",
            password="ClientePassword!2026",
            first_name="Luis",
        )
        cliente_b = user_model.objects.create_user(
            username="cliente_msg_b",
            email="cliente.b@example.com",
            password="ClientePassword!2026",
            first_name="Elena",
        )
        admin_atencion = user_model.objects.create_user(
            username="admin_atencion",
            email="atencion@example.com",
            password="AdminPassword!2026",
            is_staff=True,
        )
        admin_atencion.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="contacto",
                codename="view_mensajecontacto",
            ),
            Permission.objects.get(
                content_type__app_label="contacto",
                codename="change_mensajecontacto",
            ),
        )

        # Cliente A abre consulta ligada al producto desde /cuenta/mensajes/nuevo/
        self.client.force_login(cliente_a)
        with override_settings(
            EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
            CONTACTO_NOTIFICACION_EMAIL="equipo@impulsodigital.com.de",
        ):
            creacion = self.client.post(
                reverse("usuarios:mensaje_nuevo"),
                {
                    "producto": producto.pk,
                    "canal_preferido": MensajeContacto.CanalPreferido.WHATSAPP,
                    "telefono_whatsapp": "+58 412 555 0199",
                    "red_social": "@luisbrand",
                    "asunto": "Cotización Sistema POS Pro",
                    "mensaje": "¿Incluye sincronización de inventario?",
                },
            )
            solicitud = MensajeContacto.objects.get(asunto="Cotización Sistema POS Pro")
            self.assertRedirects(
                creacion,
                reverse("usuarios:mensaje_detalle", args=[solicitud.pk]),
            )
            self.assertEqual(solicitud.cliente, cliente_a)
            self.assertEqual(solicitud.producto, producto)
            self.assertEqual(len(mail.outbox), 1)
            self.assertIn("Sistema POS Pro", mail.outbox[0].body)

        # Cliente B NO puede ver ni responder el hilo de Cliente A (404)
        self.client.force_login(cliente_b)
        self.assertEqual(
            self.client.get(reverse("usuarios:mensaje_detalle", args=[solicitud.pk])).status_code,
            404,
        )

        # Administrador delegado responde en el hilo desde /panel/contacto/ con copia SMTP
        self.client.force_login(admin_atencion)
        detalle_panel = self.client.get(
            reverse("panel:mensaje_contacto_detalle", args=[solicitud.pk])
        )
        self.assertEqual(detalle_panel.status_code, 200)
        self.assertContains(detalle_panel, "https://wa.me/584125550199")
        self.assertContains(detalle_panel, "https://instagram.com/luisbrand")

        with override_settings(
            EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        ):
            resp_equipo = self.client.post(
                reverse("panel:mensaje_contacto_responder", args=[solicitud.pk]),
                {
                    "canal_entrega": MensajeContacto.CanalPreferido.CORREO,
                    "cuerpo": "Sí, incluye inventario en tiempo real y reportes diarios.",
                    "enviar_correo": "on",
                },
            )
            self.assertRedirects(
                resp_equipo,
                reverse("panel:mensaje_contacto_detalle", args=[solicitud.pk]),
            )
            solicitud.refresh_from_db()
            self.assertEqual(solicitud.estado, MensajeContacto.Estado.RESPONDIDO)
            respuesta_bd = solicitud.respuestas.get(origen=RespuestaMensaje.Origen.EQUIPO)
            self.assertTrue(respuesta_bd.enviado_por_correo)
            self.assertEqual(len(mail.outbox), 2)
            self.assertEqual(mail.outbox[-1].to, ["cliente.a@example.com"])

        # Cliente A ve la respuesta en su hilo y envía una réplica (reabre estado a NUEVO)
        self.client.force_login(cliente_a)
        hilo_cliente = self.client.get(
            reverse("usuarios:mensaje_detalle", args=[solicitud.pk])
        )
        self.assertContains(hilo_cliente, "inventario en tiempo real")
        self.assertContains(hilo_cliente, "https://wa.me/")

        replica = self.client.post(
            reverse("usuarios:mensaje_detalle", args=[solicitud.pk]),
            {"cuerpo": "Perfecto, necesito para 3 sucursales."},
        )
        self.assertRedirects(
            replica,
            reverse("usuarios:mensaje_detalle", args=[solicitud.pk]),
        )
        solicitud.refresh_from_db()
        self.assertEqual(solicitud.estado, MensajeContacto.Estado.NUEVO)
        self.assertEqual(solicitud.respuestas.count(), 2)

    def test_api_chat_tiempo_real_cliente_y_panel(self):
        import json
        from aplicaciones.contacto.models import MensajeContacto

        user_model = get_user_model()
        cliente = user_model.objects.create_user(
            username="cli_rt",
            email="cli.rt@example.com",
            password="ClientePassword!2026",
            first_name="Sofía",
        )
        otro_cliente = user_model.objects.create_user(
            username="cli_rt_otro",
            email="otro.rt@example.com",
            password="ClientePassword!2026",
        )
        asesor = user_model.objects.create_user(
            username="asesor_rt",
            email="asesor.rt@example.com",
            password="AdminPassword!2026",
            is_staff=True,
        )
        asesor.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="contacto",
                codename="view_mensajecontacto",
            ),
            Permission.objects.get(
                content_type__app_label="contacto",
                codename="change_mensajecontacto",
            ),
        )
        solicitud = MensajeContacto.objects.create(
            cliente=cliente,
            nombre="Sofía",
            correo=cliente.email,
            asunto="Proyecto B2B",
            mensaje="Quisiera detalles del sistema.",
        )

        # Cliente envía mensaje por API JSON
        self.client.force_login(cliente)
        resp_post = self.client.post(
            reverse("usuarios:mensaje_api", args=[solicitud.pk]),
            data=json.dumps({"cuerpo": "Hola, ¿tienen disponibilidad esta semana?"}),
            content_type="application/json",
        )
        self.assertEqual(resp_post.status_code, 201)
        data_post = resp_post.json()
        self.assertTrue(data_post["ok"])
        msg1_id = data_post["mensaje"]["id"]

        # Otro cliente recibe 404 en la API
        self.client.force_login(otro_cliente)
        self.assertEqual(
            self.client.get(reverse("usuarios:mensaje_api", args=[solicitud.pk])).status_code,
            404,
        )

        # Asesor sincroniza vía API (?after=0) y responde en tiempo real
        self.client.force_login(asesor)
        poll_panel = self.client.get(
            reverse("panel:mensaje_contacto_api", args=[solicitud.pk]),
            {"after": 0},
        )
        self.assertEqual(poll_panel.status_code, 200)
        self.assertEqual(len(poll_panel.json()["mensajes"]), 1)

        resp_panel = self.client.post(
            reverse("panel:mensaje_contacto_api", args=[solicitud.pk]),
            data=json.dumps(
                {
                    "cuerpo": "Claro Sofía, podemos reunirnos mañana a las 10 AM.",
                    "canal_entrega": MensajeContacto.CanalPreferido.PLATAFORMA,
                    "enviar_correo": False,
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(resp_panel.status_code, 201)
        self.assertEqual(resp_panel.json()["estado"], MensajeContacto.Estado.RESPONDIDO)

        # Cliente hace polling con ?after=msg1_id y recibe solo la respuesta nueva
        self.client.force_login(cliente)
        poll_cli = self.client.get(
            reverse("usuarios:mensaje_api", args=[solicitud.pk]),
            {"after": msg1_id},
        )
        self.assertEqual(poll_cli.status_code, 200)
        cli_data = poll_cli.json()
        self.assertEqual(len(cli_data["mensajes"]), 1)
        self.assertIn("10 AM", cli_data["mensajes"][0]["cuerpo"])
        self.assertEqual(cli_data["estado"], MensajeContacto.Estado.RESPONDIDO)
        # El mensaje del cliente quedó marcado como leído al ser consultado por el asesor
        self.assertIn(msg1_id, cli_data["leidos_ids"])

    @override_settings(AXES_ENABLED=False)
    def test_rate_limit_bloquea_fuerza_bruta_en_login_del_panel(self):
        url_login = reverse("panel:login")
        for _ in range(10):
            resp = self.client.post(
                url_login,
                {"username": "inexistente", "password": "clave-incorrecta"},
            )
            self.assertEqual(resp.status_code, 200)

        bloqueado = self.client.post(
            url_login,
            {"username": "inexistente", "password": "clave-incorrecta"},
        )
        self.assertEqual(bloqueado.status_code, 429)
        self.assertIn("Retry-After", bloqueado.headers)

    def test_presupuesto_completo_productos_servicios_y_mano_de_obra_usd(self):
        from decimal import Decimal
        import json
        import uuid

        from aplicaciones.contacto.models import ItemPresupuesto, Presupuesto

        producto = Producto.objects.create(
            nombre="Empaque Premium USD",
            slug="empaque-premium-usd",
            resumen="Sistema de empaque.",
            descripcion="Detalle completo.",
            precio_desde=Decimal("450.00"),
            costo_mano_obra=Decimal("180.00"),
            activo=True,
        )
        servicio = Servicio.objects.create(
            titulo="Despliegue Proxmox Dedicado",
            slug="despliegue-proxmox-dedicado",
            resumen="Instalación profesional.",
            descripcion="Servidor dedicado listo.",
            estado=EstadoContenido.PUBLICADO,
            fecha_publicacion=timezone.now(),
            precio_desde=Decimal("400.00"),
            costo_mano_obra=Decimal("200.00"),
        )

        # Catálogo y servicios muestran precios en USD y atributos del carrito
        resp_cat = self.client.get(reverse("catalogo:lista"))
        self.assertContains(resp_cat, "$450.00 USD")
        resp_srv = self.client.get(reverse("servicios:lista"))
        self.assertContains(resp_srv, "$400.00 USD")
        self.assertContains(resp_srv, "data-item-type=\"servicio\"")

        # POST de presupuesto completo (intentando falsificar precios desde el cliente: debe ignorarse)
        seleccion = json.dumps(
            [
                {"type": "producto", "slug": producto.slug, "quantity": 2, "price": 1},
                {"type": "servicio", "slug": servicio.slug, "quantity": 1, "price": 1},
            ]
        )
        resp_post = self.client.post(
            reverse("contacto:formulario"),
            {
                "nombre": "Carlos Méndez",
                "correo": "carlos@empresa.com",
                "telefono_whatsapp": "+584241112233",
                "canal_preferido": MensajeContacto.CanalPreferido.WHATSAPP,
                "asunto": "Presupuesto completo tienda y servidor",
                "mensaje": "Necesitamos lanzar nuestra nueva marca con catálogo y despliegue.",
                "modelo_negocio": Presupuesto.ModeloNegocio.LLAVE_EN_MANO,
                "empresa_negocio": "Café Andino",
                "sector_industria": "Alimentos",
                "objetivo_principal": "Vender catálogo online y empaques",
                "contenido_requerido": ["branding", "copywriting"],
                "estado_material": Presupuesto.EstadoMaterial.DESDE_CERO,
                "complejidad": Presupuesto.Complejidad.INTERMEDIA,
                "urgencia": Presupuesto.Urgencia.PRIORITARIA,
                "seleccion_json": seleccion,
                "modo_presupuesto": "1",
                "sitio_web": "",
            },
        )
        presupuesto = Presupuesto.objects.get()
        self.assertRedirects(resp_post, presupuesto.get_absolute_url())
        self.assertEqual(presupuesto.items.count(), 2)
        self.assertEqual(presupuesto.subtotal_productos, Decimal("900.00"))
        self.assertEqual(presupuesto.subtotal_servicios, Decimal("400.00"))
        # Contenido: base desde_cero ($180) + 2 bloques × $65 ($130) = $310.00
        self.assertEqual(presupuesto.costo_contenido, Decimal("310.00"))
        # Mano de obra base: (180*2 + 200*1) = 560 * 1.0 (modelo) * 1.20 (intermedia) = $672.00
        self.assertEqual(presupuesto.mano_obra_base, Decimal("672.00"))
        # Urgencia prioritaria (+15% sobre 672 + 310 = 982) = $147.30
        self.assertEqual(presupuesto.recargo_urgencia, Decimal("147.30"))
        self.assertEqual(presupuesto.total_mano_obra, Decimal("1129.30"))
        self.assertEqual(presupuesto.total_estimado, Decimal("2429.30"))
        self.assertEqual(presupuesto.anticipo_sugerido, Decimal("1214.65"))

        # Documento oficial renderiza con 200 y token inválido devuelve 404
        doc_resp = self.client.get(presupuesto.get_absolute_url())
        self.assertEqual(doc_resp.status_code, 200)
        self.assertContains(doc_resp, presupuesto.folio)
        self.assertContains(doc_resp, "2429.30")
        self.assertContains(doc_resp, "Café Andino")
        self.assertEqual(
            self.client.get(
                reverse("contacto:presupuesto_detalle", args=[presupuesto.pk, uuid.uuid4()])
            ).status_code,
            404,
        )

    def test_capas_ciberseguridad_csp_axes_y_2fa_otp_en_admin(self):
        from django_otp.plugins.otp_totp.models import TOTPDevice
        from django_otp.oath import totp

        # 1. Cabecera Content-Security-Policy activa y restrictiva (django-csp 4.x)
        home_resp = self.client.get(reverse("inicio:principal"))
        self.assertEqual(home_resp.status_code, 200)
        csp_header = home_resp.headers.get("Content-Security-Policy", "")
        self.assertIn("default-src 'self'", csp_header)
        self.assertIn("frame-ancestors 'none'", csp_header)
        self.assertIn("object-src 'none'", csp_header)

        # 2. django-axes bloquea fuerza bruta al llegar a AXES_FAILURE_LIMIT (5)
        url_login = reverse("panel:login")
        for _ in range(4):
            resp = self.client.post(
                url_login,
                {"username": "atacante_axes", "password": "clave-invalida"},
            )
            self.assertEqual(resp.status_code, 200)
        bloqueo_axes = self.client.post(
            url_login,
            {"username": "atacante_axes", "password": "clave-invalida"},
        )
        self.assertEqual(bloqueo_axes.status_code, 429)
        self.assertContains(bloqueo_axes, "Acceso pausado por seguridad", status_code=429)
        self.assertContains(bloqueo_axes, "data-lockout-redirect", status_code=429)
        self.assertNotContains(bloqueo_axes, "Account locked", status_code=429)

        # 3. 2FA OTP: enrolamiento QR en /panel/seguridad/2fa/ y bloqueo estricto en /admin/
        user_model = get_user_model()
        root = user_model.objects.create_superuser(
            username="root_otp_sec",
            email="root.otp@example.com",
            password="RootPassword!2026",
        )
        self.client.force_login(
            root,
            backend="django.contrib.auth.backends.ModelBackend",
        )

        qr_resp = self.client.get(reverse("panel:seguridad_2fa"))
        self.assertEqual(qr_resp.status_code, 200)
        self.assertContains(qr_resp, "data:image/svg+xml;base64,")

        dispositivo = TOTPDevice.objects.get(user=root, confirmed=False)
        codigo_valido = f"{totp(dispositivo.bin_key):06d}"

        # Al confirmar el dispositivo (sin verificar otra sesión), /admin/ exige 2FA
        dispositivo.confirmed = True
        dispositivo.save(update_fields=["confirmed"])
        admin_sin_otp = self.client.get(reverse("admin:index"))
        self.assertEqual(admin_sin_otp.status_code, 302)
        self.assertIn("/admin/login/", admin_sin_otp["Location"])

        # Verificamos la sesión vía código TOTP en /panel/seguridad/2fa/
        verif_resp = self.client.post(
            reverse("panel:seguridad_2fa"),
            {"accion": "verificar", "codigo": codigo_valido},
        )
        self.assertRedirects(verif_resp, reverse("panel:seguridad_2fa"))

        # Ahora con OTP verificado, /admin/ responde 200 OK
        admin_con_otp = self.client.get(reverse("admin:index"))
        self.assertEqual(admin_con_otp.status_code, 200)

        # Desactivar 2FA sin contraseña ni código TOTP debe ser rechazado (400)
        desact_sin_creds = self.client.post(
            reverse("panel:seguridad_2fa"),
            {"accion": "desactivar"},
        )
        self.assertEqual(desact_sin_creds.status_code, 400)
        self.assertTrue(
            TOTPDevice.objects.filter(user=root, confirmed=True).exists()
        )

        # Desactivar 2FA con contraseña y un código TOTP de la siguiente ventana funciona
        dispositivo.refresh_from_db()
        dispositivo.last_t = -1
        dispositivo.save(update_fields=["last_t"])
        codigo_desact = f"{totp(dispositivo.bin_key):06d}"
        desact_ok = self.client.post(
            reverse("panel:seguridad_2fa"),
            {
                "accion": "desactivar",
                "contrasena": "RootPassword!2026",
                "codigo": codigo_desact,
            },
        )
        self.assertRedirects(desact_ok, reverse("panel:seguridad_2fa"))
        self.assertFalse(
            TOTPDevice.objects.filter(user=root, confirmed=True).exists()
        )

    def test_cliente_no_accede_a_mensajes_ajenos_por_correo_no_verificado(self):
        from aplicaciones.contacto.models import MensajeContacto

        solicitud_anonima = MensajeContacto.objects.create(
            cliente=None,
            nombre="Víctima Anónima",
            correo="victima.idor@example.com",
            asunto="Proyecto confidencial",
            mensaje="Detalles privados del presupuesto.",
        )
        atacante = get_user_model().objects.create_user(
            username="atacante_idor",
            email="victima.idor@example.com",
            password="AtacantePassword!2026",
        )
        self.client.force_login(atacante)

        self.assertEqual(
            self.client.get(
                reverse("usuarios:mensaje_detalle", args=[solicitud_anonima.pk])
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                reverse("usuarios:mensaje_api", args=[solicitud_anonima.pk])
            ).status_code,
            404,
        )

    def test_usuario_admin_protege_superusuario_contra_cambios_de_staff(self):
        from django.contrib.admin.sites import AdminSite
        from django.test import RequestFactory
        from aplicaciones.usuarios.admin import UsuarioAdmin

        user_model = get_user_model()
        root = user_model.objects.create_superuser(
            username="root_guard",
            email="root.guard@example.com",
            password="RootPassword!2026",
        )
        staff = user_model.objects.create_user(
            username="staff_guard",
            email="staff.guard@example.com",
            password="StaffPassword!2026",
            is_staff=True,
        )
        staff.user_permissions.add(
            Permission.objects.get(content_type__app_label="auth", codename="change_user")
        )
        request = RequestFactory().get("/admin/auth/user/")
        request.user = staff
        model_admin = UsuarioAdmin(user_model, AdminSite())

        self.assertFalse(model_admin.has_change_permission(request, root))
        self.assertIn("is_superuser", model_admin.get_readonly_fields(request, staff))
        self.assertIn("user_permissions", model_admin.get_readonly_fields(request, staff))

    @override_settings(STUDIO_WHATSAPP_NUMBER="584149998877")
    def test_whatsapp_estudio_usa_setting_en_base_y_presupuesto_y_deduplica_contenido(self):
        from decimal import Decimal
        from aplicaciones.contacto.models import Presupuesto
        from aplicaciones.contacto.presupuesto import calcular_totales_presupuesto

        home = self.client.get(reverse("inicio:principal"))
        self.assertContains(home, "https://wa.me/584149998877")

        totales_unicos = calcular_totales_presupuesto(
            [],
            estado_material=Presupuesto.EstadoMaterial.PARCIAL,
            contenido_requerido=["branding"],
        )
        totales_duplicados = calcular_totales_presupuesto(
            [],
            estado_material=Presupuesto.EstadoMaterial.PARCIAL,
            contenido_requerido=["branding", "branding", "branding"],
        )
        self.assertEqual(
            totales_unicos["costo_contenido"],
            totales_duplicados["costo_contenido"],
        )

        presupuesto = Presupuesto.objects.create(
            modelo_negocio=Presupuesto.ModeloNegocio.LLAVE_EN_MANO,
            total_estimado=Decimal("500.00"),
        )
        detalle = self.client.get(presupuesto.get_absolute_url())
        self.assertEqual(detalle.status_code, 200)
        self.assertContains(detalle, "https://wa.me/584149998877")

        prod_negativo = Producto(
            nombre="Prod Inválido",
            resumen="Resumen",
            descripcion="Desc",
            precio_desde=Decimal("-10.00"),
        )
        with self.assertRaises(ValidationError):
            prod_negativo.clean()

    def test_agente_chat_usa_gemini_api_con_salida_estructurada_y_respaldo_local(self):
        import json
        from types import SimpleNamespace
        from unittest.mock import MagicMock, patch

        producto = Producto.objects.create(
            nombre="Sistema ERP Pro",
            resumen="Gestión integral de ventas e inventario",
            descripcion="Automatización completa para pymes",
            activo=True,
        )

        fake_interaction = SimpleNamespace(
            output_text=json.dumps(
                {
                    "respuesta": "Te recomiendo Sistema ERP Pro para centralizar ventas e inventario.",
                    "slugs_recomendados": [producto.slug, "slug-inexistente-alucinado"],
                }
            )
        )
        fake_client = MagicMock()
        fake_client.interactions.create.return_value = fake_interaction

        with override_settings(GEMINI_API_KEY="fake-test-key", GEMINI_MODEL="gemini-helium"):
            with patch("google.genai.Client", return_value=fake_client):
                resp = self.client.post(
                    reverse("catalogo:agente_chat"),
                    data=json.dumps(
                        {
                            "mensaje": "Busco controlar inventario y ventas",
                            "seleccion": [{"name": ""}],
                        }
                    ),
                    content_type="application/json",
                )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["motor"], "gemini")
        self.assertIn("Sistema ERP Pro", data["respuesta"])
        self.assertEqual(len(data["productos"]), 1)
        self.assertEqual(data["productos"][0]["nombre"], "Sistema ERP Pro")
        fake_client.interactions.create.assert_called_once()
        _, kwargs = fake_client.interactions.create.call_args
        self.assertEqual(kwargs["model"], "gemini-helium")
        self.assertFalse(kwargs["store"])

        # Si Gemini falla, cae automáticamente al motor local sin romper la respuesta
        fake_client_err = MagicMock()
        fake_client_err.interactions.create.side_effect = RuntimeError("timeout")
        with override_settings(GEMINI_API_KEY="fake-test-key"):
            with patch("google.genai.Client", return_value=fake_client_err):
                resp_fallback = self.client.post(
                    reverse("catalogo:agente_chat"),
                    data=json.dumps({"mensaje": "Necesito inventario"}),
                    content_type="application/json",
                )
        self.assertEqual(resp_fallback.status_code, 200)
        self.assertEqual(resp_fallback.json()["motor"], "local")

    def test_pasarela_hibrida_sandbox_y_webhook_stripe_firmado(self):
        from decimal import Decimal
        import hashlib
        import hmac
        import json
        import time
        from aplicaciones.contacto.models import MensajeContacto, Presupuesto
        from aplicaciones.pagos.models import Pago
        from aplicaciones.pagos.pasarelas import resumir_estado_pagos_presupuesto

        solicitud = MensajeContacto.objects.create(
            nombre="Elena Rivas",
            correo="elena.pagos@example.com",
            asunto="Presupuesto Web",
            mensaje="Quiero iniciar el proyecto.",
        )
        presupuesto = Presupuesto.objects.create(
            solicitud=solicitud,
            modelo_negocio=Presupuesto.ModeloNegocio.LLAVE_EN_MANO,
            total_estimado=Decimal("1000.00"),
            anticipo_sugerido=Decimal("500.00"),
        )

        # 1. Checkout renderiza y expone CSP compatible con redirección a Stripe/PayPal
        url_checkout = reverse("pagos:checkout", args=[presupuesto.pk, presupuesto.token])
        get_resp = self.client.get(url_checkout)
        self.assertEqual(get_resp.status_code, 200)
        self.assertContains(get_resp, presupuesto.folio)
        self.assertIn("https://checkout.stripe.com", get_resp.headers.get("Content-Security-Policy", ""))

        # 2. Pago de anticipo vía Stripe en modo Sandbox (monto calculado 100% en servidor)
        post_resp = self.client.post(
            url_checkout,
            {"modalidad": Pago.Modalidad.ANTICIPO, "metodo": Pago.Metodo.STRIPE},
        )
        self.assertEqual(post_resp.status_code, 302)
        pago1 = Pago.objects.get(presupuesto=presupuesto)
        self.assertEqual(pago1.monto_usd, Decimal("500.00"))
        self.assertTrue(pago1.es_sandbox)
        self.assertIn("/pagos/sandbox/", post_resp["Location"])

        # Aprobar pago sandbox
        sandbox_resp = self.client.post(post_resp["Location"], {"decision": "aprobar"})
        self.assertRedirects(sandbox_resp, pago1.get_absolute_url())
        pago1.refresh_from_db()
        self.assertEqual(pago1.estado, Pago.Estado.APROBADO)
        resumen_parcial = resumir_estado_pagos_presupuesto(presupuesto)
        self.assertEqual(resumen_parcial["saldo_pendiente"], Decimal("500.00"))
        self.assertEqual(resumen_parcial["estado_clave"], "anticipo_cubierto")

        # 3. Liquidar saldo restante vía Webhook firmado de Stripe
        pago2 = Pago.objects.create(
            presupuesto=presupuesto,
            modalidad=Pago.Modalidad.SALDO,
            metodo=Pago.Metodo.STRIPE,
            estado=Pago.Estado.PENDIENTE,
            monto_usd=Decimal("500.00"),
            referencia_externa="cs_live_test_999",
        )
        webhook_url = reverse("pagos:stripe_webhook")
        payload_bytes = json.dumps(
            {
                "type": "checkout.session.completed",
                "data": {
                    "object": {
                        "id": "cs_live_test_999",
                        "client_reference_id": str(pago2.token),
                        "payment_intent": "pi_live_999",
                    }
                },
            }
        ).encode("utf-8")

        with override_settings(STRIPE_WEBHOOK_SECRET="whsec_test_secret_123"):
            # Firma inválida debe rechazarse con 403
            bad_wh = self.client.post(
                webhook_url,
                data=payload_bytes,
                content_type="application/json",
                HTTP_STRIPE_SIGNATURE="t=12345,v1=invalid",
            )
            self.assertEqual(bad_wh.status_code, 403)

            # Firma HMAC-SHA256 oficial aprueba el pago automáticamente
            ts = int(time.time())
            firma = hmac.new(
                b"whsec_test_secret_123",
                f"{ts}.".encode("utf-8") + payload_bytes,
                hashlib.sha256,
            ).hexdigest()
            ok_wh = self.client.post(
                webhook_url,
                data=payload_bytes,
                content_type="application/json",
                HTTP_STRIPE_SIGNATURE=f"t={ts},v1={firma}",
            )
            self.assertEqual(ok_wh.status_code, 200)

        pago2.refresh_from_db()
        self.assertEqual(pago2.estado, Pago.Estado.APROBADO)
        self.assertEqual(pago2.referencia_externa, "pi_live_999")
        resumen_final = resumir_estado_pagos_presupuesto(presupuesto)
        self.assertEqual(resumen_final["estado_clave"], "pagado")
        self.assertFalse(resumen_final["puede_pagar"])

    def test_pasarela_hibrida_pago_manual_comprobante_y_conciliacion_panel(self):
        from decimal import Decimal
        from django.core.files.uploadedfile import SimpleUploadedFile
        from aplicaciones.contacto.models import MensajeContacto, Presupuesto, RespuestaMensaje
        from aplicaciones.pagos.models import ConfiguracionPago, Pago

        solicitud = MensajeContacto.objects.create(
            nombre="Carlos Méndez",
            correo="carlos.zelle@example.com",
            asunto="Catálogo y Packaging",
            mensaje="Envío anticipo por Zelle.",
        )
        presupuesto = Presupuesto.objects.create(
            solicitud=solicitud,
            modelo_negocio=Presupuesto.ModeloNegocio.POR_FASES,
            total_estimado=Decimal("800.00"),
            anticipo_sugerido=Decimal("280.00"),
        )
        url_checkout = reverse("pagos:checkout", args=[presupuesto.pk, presupuesto.token])

        # Sin referencia ni titular, el método manual rechaza la solicitud
        err_resp = self.client.post(
            url_checkout,
            {"modalidad": Pago.Modalidad.ANTICIPO, "metodo": Pago.Metodo.ZELLE},
        )
        self.assertEqual(err_resp.status_code, 200)
        self.assertEqual(Pago.objects.count(), 0)

        # Con referencia, titular y comprobante PDF válido crea pago EN_REVISION
        pdf_fake = SimpleUploadedFile(
            "comprobante-zelle.pdf",
            b"%PDF-1.4 comprobante de prueba",
            content_type="application/pdf",
        )
        ok_resp = self.client.post(
            url_checkout,
            {
                "modalidad": Pago.Modalidad.ANTICIPO,
                "metodo": Pago.Metodo.ZELLE,
                "referencia_externa": "ZELLE-884422",
                "titular_origen": "Carlos Méndez (carlos@mail.com)",
                "comprobante": pdf_fake,
                "notas_cliente": "Enviado desde Bank of America",
            },
        )
        pago = Pago.objects.get(presupuesto=presupuesto)
        self.assertRedirects(ok_resp, pago.get_absolute_url())
        self.assertEqual(pago.estado, Pago.Estado.EN_REVISION)
        self.assertEqual(pago.monto_usd, Decimal("280.00"))
        self.assertTrue(RespuestaMensaje.objects.filter(solicitud=solicitud).exists())

        # Conciliación y configuración desde /panel/pagos/
        root = get_user_model().objects.create_superuser(
            username="root_pagos_test",
            email="root.pagos@example.com",
            password="RootPassword!2026",
        )
        self.client.force_login(
            root,
            backend="django.contrib.auth.backends.ModelBackend",
        )
        self.assertEqual(self.client.get(reverse("panel:pagos")).status_code, 200)
        self.assertEqual(
            self.client.get(reverse("panel:pago_detalle", args=[pago.pk])).status_code,
            200,
        )
        aprobar_resp = self.client.post(
            reverse("panel:pago_detalle", args=[pago.pk]),
            {"accion": "aprobar", "notas_internas": "Verificado en cuenta Zelle"},
        )
        self.assertRedirects(aprobar_resp, reverse("panel:pago_detalle", args=[pago.pk]))
        pago.refresh_from_db()
        self.assertEqual(pago.estado, Pago.Estado.APROBADO)
        self.assertEqual(pago.verificado_por, root)

        # Configuración de cuentas receptoras desde el panel
        cfg_resp = self.client.post(
            reverse("panel:pagos_configuracion"),
            {
                "stripe_activo": "on",
                "paypal_activo": "on",
                "zelle_activo": "on",
                "binance_activo": "on",
                "pago_movil_activo": "on",
                "transferencia_activo": "on",
                "ubii_activo": "on",
                "modo_sandbox": "on",
                "tasa_cambio_ves": "52.40",
                "zelle_titular": "Impulso Digital LLC",
                "zelle_correo": "cobros@impulsodigital.com.de",
                "binance_id": "99887766",
                "binance_red": "USDT TRC20",
                "pago_movil_banco": "Banesco",
                "pago_movil_telefono": "0424-1337866",
                "pago_movil_documento": "V-12345678",
                "transferencia_banco": "Mercantil",
                "transferencia_titular": "Impulso Digital",
                "transferencia_cuenta": "01050000112233445566",
                "transferencia_documento": "J-123456789",
                "ubii_comercio": "Impulso Digital CA",
                "ubii_identificador": "0424-1337866 / ubii@impulsodigital.com.de",
                "ubii_nota": "Ubii App · Pago Móvil / Tarjeta",
                "instrucciones_adicionales": "Gracias por tu pago.",
            },
        )
        self.assertRedirects(cfg_resp, reverse("panel:pagos_configuracion"))
        cfg = ConfiguracionPago.obtener()
        self.assertEqual(cfg.tasa_cambio_ves, Decimal("52.40"))
        self.assertEqual(cfg.zelle_correo, "cobros@impulsodigital.com.de")
        self.assertEqual(cfg.ubii_comercio, "Impulso Digital CA")

        # Reporte de saldo restante vía Ubii Pagos con conversión referencial en Bs.
        ubii_resp = self.client.post(
            url_checkout,
            {
                "modalidad": Pago.Modalidad.SALDO,
                "metodo": Pago.Metodo.UBII,
                "referencia_externa": "UBII-995511",
                "titular_origen": "Carlos Méndez · 0414-5556677",
            },
        )
        pago_ubii = Pago.objects.get(presupuesto=presupuesto, metodo=Pago.Metodo.UBII)
        self.assertRedirects(ubii_resp, pago_ubii.get_absolute_url())
        self.assertEqual(pago_ubii.estado, Pago.Estado.EN_REVISION)
        self.assertEqual(pago_ubii.monto_usd, Decimal("520.00"))
        self.assertEqual(pago_ubii.monto_referencia_local, Decimal("27248.00"))

    def test_alertas_movil_whatsapp_telegram_smtp_y_panel_notificaciones(self):
        import json
        from unittest.mock import MagicMock, patch
        from django.core import mail
        from aplicaciones.contacto.alertas import enviar_alerta_movil, estado_canales_alerta
        from aplicaciones.contacto.models import MensajeContacto

        llamadas = []

        def fake_urlopen(req, timeout=5, **kwargs):
            llamadas.append((req.full_url, req.get_method()))
            resp = MagicMock()
            resp.status = 200
            resp.__enter__.return_value = resp
            resp.__exit__.return_value = False
            return resp

        with override_settings(
            STUDIO_WHATSAPP_NUMBER="584241337866",
            WHATSAPP_PHONE_NUMBER_ID="1234567890",
            WHATSAPP_ACCESS_TOKEN="wa_token_test",
            CALLMEBOT_API_KEY="cb_key_test",
            TELEGRAM_BOT_TOKEN="tg_bot_test",
            TELEGRAM_CHAT_ID="987654321",
            NTFY_TOPIC_URL="https://ntfy.sh/impulso-digital-test",
            ALERT_WEBHOOK_URL="https://hooks.example.com/impulso",
            CONTACTO_NOTIFICACION_EMAIL="dueno@impulsodigital.com.de",
            EMAIL_HOST="smtp.example.com",
        ):
            estado = estado_canales_alerta()
            self.assertTrue(estado["whatsapp_cloud"])
            self.assertTrue(estado["whatsapp_callmebot"])
            self.assertTrue(estado["telegram"])
            self.assertTrue(estado["ntfy"])
            self.assertTrue(estado["webhook"])
            self.assertTrue(estado["smtp"])

            with patch("aplicaciones.contacto.alertas.urlopen", side_effect=fake_urlopen):
                res = enviar_alerta_movil(
                    "nueva_solicitud",
                    "Nueva consulta",
                    "Cliente solicita cotización",
                    enlace="https://impulsodigital.com.de/panel/contacto/",
                )
            self.assertTrue(all(res.values()))
            urls = [u for u, _ in llamadas]
            self.assertTrue(any("graph.facebook.com" in u for u in urls))
            self.assertTrue(any("api.callmebot.com" in u for u in urls))
            self.assertTrue(any("api.telegram.org" in u for u in urls))
            self.assertTrue(any("ntfy.sh/impulso-digital-test" in u for u in urls))
            self.assertTrue(any("hooks.example.com/impulso" in u for u in urls))

            # Chat en vivo del cliente dispara alerta móvil/WhatsApp + correo
            llamadas.clear()
            mail.outbox.clear()
            cliente = get_user_model().objects.create_user(
                username="cliente_alerta",
                email="cliente.alerta@example.com",
                password="ClientePassword!2026",
            )
            solicitud = MensajeContacto.objects.create(
                cliente=cliente,
                nombre="Luis Torres",
                correo="cliente.alerta@example.com",
                telefono_whatsapp="+584121112233",
                asunto="Duda sobre envío",
                mensaje="Hola equipo",
            )
            self.client.force_login(
                cliente, backend="django.contrib.auth.backends.ModelBackend"
            )
            with patch("aplicaciones.contacto.alertas.urlopen", side_effect=fake_urlopen):
                api_resp = self.client.post(
                    reverse("usuarios:mensaje_api", args=[solicitud.pk]),
                    data=json.dumps({"cuerpo": "¿Me confirman si ya recibieron mi pago?"}),
                    content_type="application/json",
                )
            self.assertEqual(api_resp.status_code, 201)
            self.assertEqual(len(llamadas), 5)
            self.assertEqual(len(mail.outbox), 1)

            # Panel de alertas móvil / WhatsApp y botón de prueba
            root = get_user_model().objects.create_superuser(
                username="root_alertas",
                email="root.alertas@example.com",
                password="RootPassword!2026",
            )
            self.client.force_login(
                root, backend="django.contrib.auth.backends.ModelBackend"
            )
            panel_url = reverse("panel:notificaciones_movil")
            self.assertEqual(self.client.get(panel_url).status_code, 200)
            llamadas.clear()
            with patch("aplicaciones.contacto.alertas.urlopen", side_effect=fake_urlopen):
                prueba_resp = self.client.post(panel_url)
            self.assertRedirects(prueba_resp, panel_url)
            self.assertEqual(len(llamadas), 5)

            # Guardar redes sociales desde el panel y verificar su renderizado público
            redes_resp = self.client.post(
                panel_url,
                {
                    "accion": "guardar_redes",
                    "whatsapp_numero": "",
                    "whatsapp_mensaje": "Hola Impulso Digital",
                    "instagram": "@impulsodigital",
                    "telegram": "@impulsodigital_bot",
                    "tiktok": "@impulsodigital",
                    "correo_publico": "hola@impulsodigital.com.de",
                },
            )
            self.assertRedirects(redes_resp, panel_url)
            home_redes = self.client.get(reverse("inicio:principal"))
            self.assertContains(home_redes, "https://instagram.com/impulsodigital")
            self.assertContains(home_redes, "https://t.me/impulsodigital_bot")
            self.assertContains(home_redes, "https://www.tiktok.com/@impulsodigital")
            self.assertContains(home_redes, "mailto:hola@impulsodigital.com.de")

    def test_auditoria_seguridad_rbac_pagos_413_seo_y_dom(self):
        from decimal import Decimal
        from unittest.mock import patch
        from django.conf import settings
        from aplicaciones.contacto.models import Presupuesto
        from aplicaciones.pagos.models import Pago

        # 1) Límites de subida alineados bajo 100 MB de Cloudflare + idioma español fijo
        self.assertEqual(settings.DATA_UPLOAD_MAX_MEMORY_SIZE, 95 * 1024 * 1024)
        self.assertEqual(settings.FILE_UPLOAD_MAX_MEMORY_SIZE, 5 * 1024 * 1024)
        self.assertEqual(Recurso.MAX_BYTES_AUDIO_VIDEO, 95 * 1024 * 1024)
        self.assertEqual(settings.LANGUAGE_CODE, "es")
        self.assertNotIn("django.middleware.locale.LocaleMiddleware", settings.MIDDLEWARE)
        self.assertEqual(settings.GEMINI_MODEL, "gemini-3.8-flash")

        # 2) Firma peligrosa rechazada en Recurso.clean() y Pago.clean()
        recurso_mal = Recurso(
            nombre="Malicioso",
            archivo=SimpleUploadedFile("test.png", b"<script>alert(1)</script>"),
        )
        with self.assertRaises(ValidationError):
            recurso_mal.clean()

        presupuesto = Presupuesto.objects.create(
            total_estimado=Decimal("300.00"),
            anticipo_sugerido=Decimal("150.00"),
        )
        pago_mal = Pago(
            presupuesto=presupuesto,
            metodo=Pago.Metodo.ZELLE,
            monto_usd=Decimal("150.00"),
            comprobante=SimpleUploadedFile("fake.pdf", b"MZ\x90\x00ejecutable"),
        )
        with self.assertRaises(ValidationError):
            pago_mal.clean()

        # 3) RBAC estricto: staff sin permisos no accede a pagos ni notificaciones/redes
        staff_editorial = get_user_model().objects.create_user(
            username="editor_sin_pagos",
            email="editor.sinpagos@example.com",
            password="EditorPassword!2026",
            is_staff=True,
        )
        self.client.force_login(
            staff_editorial, backend="django.contrib.auth.backends.ModelBackend"
        )
        self.assertEqual(self.client.get(reverse("panel:pagos")).status_code, 403)
        self.assertEqual(
            self.client.get(reverse("panel:pagos_configuracion")).status_code, 403
        )
        self.assertEqual(
            self.client.get(reverse("panel:notificaciones_movil")).status_code, 403
        )
        self.assertEqual(
            self.client.post(
                reverse("panel:notificaciones_movil"),
                {"accion": "guardar_redes", "instagram": "@hack"},
            ).status_code,
            403,
        )

        # 4) Protección PayPal contra intercambio de orden y comprobante privado
        pago_paypal = Pago.objects.create(
            presupuesto=presupuesto,
            metodo=Pago.Metodo.PAYPAL,
            estado=Pago.Estado.PENDIENTE,
            monto_usd=Decimal("150.00"),
            referencia_externa="ORDER-ORIGINAL-123",
        )
        with patch("aplicaciones.pagos.views.capturar_orden_paypal") as mock_cap:
            resp_swap = self.client.get(
                reverse("pagos:paypal_retorno", args=[pago_paypal.pk, pago_paypal.token]),
                {"token": "ORDER-AJENA-999"},
            )
        self.assertEqual(resp_swap.status_code, 302)
        mock_cap.assert_not_called()
        pago_paypal.refresh_from_db()
        self.assertEqual(pago_paypal.estado, Pago.Estado.PENDIENTE)

        with TemporaryDirectory() as carpeta_medios:
            with override_settings(MEDIA_ROOT=carpeta_medios):
                pago_comp = Pago.objects.create(
                    presupuesto=presupuesto,
                    metodo=Pago.Metodo.ZELLE,
                    estado=Pago.Estado.EN_REVISION,
                    monto_usd=Decimal("150.00"),
                    referencia_externa="ZELLE-OK-1",
                    titular_origen="Ana Perez",
                    comprobante=SimpleUploadedFile("recibo.pdf", b"%PDF-1.4\n%ok\n"),
                )
                self.assertEqual(
                    self.client.get(
                        reverse(
                            "pagos:comprobante",
                            args=[pago_comp.pk, "00000000-0000-0000-0000-000000000000"],
                        )
                    ).status_code,
                    404,
                )
                comp_resp = self.client.get(
                    reverse("pagos:comprobante", args=[pago_comp.pk, pago_comp.token])
                )
                self.assertEqual(comp_resp.status_code, 200)
                self.assertIn("no-store", comp_resp["Cache-Control"])
                comp_resp.close()

        # 5) SEO técnico, idioma español, BlogPosting, DOM limpio y login en español
        self.client.logout()
        robots = self.client.get(reverse("robots"))
        self.assertContains(robots, "Allow: /")
        self.assertContains(robots, "Disallow: /panel/")
        self.assertContains(robots, "Disallow: /cuenta/")
        self.assertContains(robots, "Disallow: /buscar/")
        self.assertContains(robots, "Sitemap: https://impulsodigital.com.de/sitemap.xml")

        sitemap = self.client.get(reverse("django_sitemap"))
        self.assertEqual(sitemap.status_code, 200)
        self.assertContains(sitemap, "/publicaciones/")
        self.assertContains(sitemap, "/proyectos/")
        self.assertContains(sitemap, "/catalogo/galeria/")
        self.assertContains(sitemap, "/contacto/")

        home = self.client.get(reverse("inicio:principal"), HTTP_ACCEPT_LANGUAGE="en-US,en;q=0.9")
        self.assertContains(home, "index, follow, max-image-preview:large")
        self.assertNotContains(home, 'src=""')
        self.assertNotContains(home, "<h2>De la idea al sistema.</h2>")
        self.assertNotContains(home, '<footer class="drawer-footer"')
        self.assertContains(home, 'alt="Logo de Impulso Digital"')

        pub = self.crear_publicacion(
            titulo="Arquitectura avanzada de sistemas empresariales y desarrollo web escalable",
            fecha_publicacion=timezone.now().replace(month=12, day=24),
        )
        det = self.client.get(pub.get_absolute_url(), HTTP_ACCEPT_LANGUAGE="en-US,en;q=0.9")
        self.assertContains(det, '"@type": "BlogPosting"')
        self.assertContains(det, '"mainEntityOfPage"')
        self.assertContains(det, '"dateModified"')
        self.assertContains(det, f"<title>{pub.titulo} | Impulso Digital</title>")
        self.assertNotContains(det, "24 Dec ")
        self.assertContains(det, "diciembre")

        pubs_list = self.client.get(reverse("publicaciones:lista"))
        proys_list = self.client.get(reverse("proyectos:lista"))
        self.assertNotContains(pubs_list, "Catálogo profesional")
        self.assertNotContains(proys_list, "Catálogo profesional")
        self.assertContains(pubs_list, "Journal editorial")
        self.assertContains(proys_list, "Portafolio seleccionado")

        login_panel = self.client.get(reverse("panel:login"), HTTP_ACCEPT_LANGUAGE="en-US,en;q=0.9")
        self.assertContains(login_panel, "noindex, nofollow")
        self.assertNotContains(login_panel, '<link rel="canonical"')
        self.assertContains(login_panel, "Contraseña:")
        self.assertNotContains(login_panel, "Activar audio")

        login_cliente = self.client.get(reverse("usuarios:login"))
        self.assertContains(login_cliente, "noindex, nofollow")
        self.assertNotContains(login_cliente, '<link rel="canonical"')

    def test_cierre_produccion_2fa_panel_stripe_sync_buscador_y_favicon(self):
        import json
        from decimal import Decimal
        from pathlib import Path
        from unittest.mock import patch
        from django_otp.oath import totp
        from django_otp.plugins.otp_totp.models import TOTPDevice
        from aplicaciones.contacto.models import Presupuesto
        from aplicaciones.pagos.models import Pago

        # 1) 2FA TOTP exigido también al entrar a /panel/ cuando está confirmado
        root = get_user_model().objects.create_superuser(
            username="root_2fa_panel",
            email="root2fa@example.com",
            password="RootPassword!2026",
        )
        disp = TOTPDevice.objects.create(
            user=root,
            name="Principal",
            confirmed=True,
        )
        self.client.force_login(root, backend="django.contrib.auth.backends.ModelBackend")
        panel_sin_otp = self.client.get(reverse("panel:inicio"))
        self.assertEqual(panel_sin_otp.status_code, 302)
        self.assertIn(reverse("panel:seguridad_2fa"), panel_sin_otp["Location"])
        self.assertIn("next=", panel_sin_otp["Location"])

        # Verificar código y comprobar redirección hacia next=/panel/
        codigo = f"{totp(disp.bin_key):06d}"
        verif = self.client.post(
            reverse("panel:seguridad_2fa"),
            {"accion": "verificar", "codigo": codigo, "next": reverse("panel:inicio")},
        )
        self.assertRedirects(verif, reverse("panel:inicio"))
        self.assertEqual(self.client.get(reverse("panel:inicio")).status_code, 200)

        # 2) Stripe retorno: rechaza session_id ajeno, aprueba paid y no miente si unpaid
        presupuesto = Presupuesto.objects.create(
            total_estimado=Decimal("400.00"),
            anticipo_sugerido=Decimal("200.00"),
        )
        pago_stripe = Pago.objects.create(
            presupuesto=presupuesto,
            metodo=Pago.Metodo.STRIPE,
            estado=Pago.Estado.PENDIENTE,
            monto_usd=Decimal("200.00"),
            referencia_externa="cs_test_real_123",
        )
        with override_settings(STRIPE_SECRET_KEY="sk_test_dummy"):
            with patch("aplicaciones.pagos.views.verificar_sesion_stripe") as mock_verif:
                resp_swap = self.client.get(
                    reverse("pagos:stripe_retorno", args=[pago_stripe.pk, pago_stripe.token]),
                    {"session_id": "cs_test_otra_999"},
                )
            self.assertEqual(resp_swap.status_code, 302)
            mock_verif.assert_not_called()

            with patch(
                "aplicaciones.pagos.views.verificar_sesion_stripe",
                return_value=(False, "", "unpaid"),
            ):
                resp_unpaid = self.client.get(
                    reverse("pagos:stripe_retorno", args=[pago_stripe.pk, pago_stripe.token]),
                    {"session_id": "cs_test_real_123"},
                    follow=True,
                )
            self.assertContains(resp_unpaid, "pendiente de confirmación")
            pago_stripe.refresh_from_db()
            self.assertEqual(pago_stripe.estado, Pago.Estado.PENDIENTE)

            with patch(
                "aplicaciones.pagos.views.verificar_sesion_stripe",
                return_value=(True, "pi_confirmado_789", "paid"),
            ):
                resp_paid = self.client.get(
                    reverse("pagos:stripe_retorno", args=[pago_stripe.pk, pago_stripe.token]),
                    {"session_id": "cs_test_real_123"},
                    follow=True,
                )
            self.assertContains(resp_paid, "confirmado correctamente vía Stripe")
            pago_stripe.refresh_from_db()
            self.assertEqual(pago_stripe.estado, Pago.Estado.APROBADO)
            self.assertEqual(pago_stripe.referencia_externa, "pi_confirmado_789")

        # 3) Buscador global incluye Producto del catálogo
        prod = Producto.objects.create(
            nombre="Tablero Inteligente Industrial",
            resumen="Monitor operativo en tiempo real",
            descripcion="Control integral",
            activo=True,
            precio_desde=Decimal("450.00"),
        )
        res_todos = self.client.get(reverse("buscador:buscar"), {"q": "Tablero Inteligente"})
        self.assertContains(res_todos, prod.nombre)
        res_prod = self.client.get(
            reverse("buscador:buscar"),
            {"q": "Tablero", "tipo": "producto"},
        )
        self.assertContains(res_prod, prod.nombre)

        # 4) /favicon.ico redirige a logo-mauricio.jpeg y datos_iniciales.json sin recursos huérfanos
        fav = self.client.get("/favicon.ico")
        self.assertIn(fav.status_code, (301, 302))
        self.assertIn("logo-mauricio.jpeg", fav["Location"])

        fixture_path = Path(__file__).resolve().parents[1] / "despliegue" / "proxmox" / "datos_iniciales.json"
        fixture_data = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.assertFalse(any(r.get("model") == "catalogo.recurso" for r in fixture_data))

    def test_cajon_seleccion_interactivo_sin_circulo_vacio(self):
        from decimal import Decimal

        producto = Producto.objects.create(
            nombre="Sistema Modular Rápido",
            resumen="Módulo de prueba para carrito rápido",
            descripcion="Descripción de prueba",
            activo=True,
            destacado=True,
            precio_desde=Decimal("320.00"),
            costo_mano_obra=Decimal("120.00"),
        )
        servicio = Servicio.objects.create(
            titulo="Consultoría Express Digital",
            descripcion="Asesoría rápida de prueba",
            estado="publicado",
            precio_desde=Decimal("180.00"),
            costo_mano_obra=Decimal("70.00"),
        )

        resp = self.client.get(reverse("inicio:principal"))
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")

        self.assertNotIn('<span class="empty-mark">○</span>', html)
        self.assertIn("data-cart-quick-list", html)
        self.assertIn("data-cart-quick-item", html)
        self.assertIn("data-cart-clear", html)

        # Extraer el bloque del cajón del carrito para validar botones y contenido
        inicio_drawer = html.index('data-cart-drawer')
        fin_drawer = html.index("</dialog>", inicio_drawer)
        drawer_html = html[inicio_drawer:fin_drawer]

        self.assertIn("data-cart-add", drawer_html)
        self.assertNotIn("data-product-card", drawer_html)
        self.assertNotIn('data-testid="add-to-cart-', drawer_html)
        self.assertIn(producto.nombre, drawer_html)
        self.assertIn("$320.00 USD", drawer_html)
        self.assertIn(servicio.titulo, drawer_html)
        self.assertIn("$180.00 USD", drawer_html)

    def test_agentes_faq_redes_servicios_y_panel_integral(self):
        from decimal import Decimal
        from aplicaciones.contacto.models import ConfiguracionRedes

        cfg = ConfiguracionRedes.obtener()
        cfg.whatsapp_numero = "584241337866"
        cfg.instagram = "@impulsodigital"
        cfg.telegram = "@impulsodigital"
        cfg.facebook = "impulsodigital"
        cfg.linkedin = "impulsodigital"
        cfg.save()

        servicio = Servicio.objects.create(
            titulo="Implementación en servidores Proxmox",
            resumen="Despliegue seguro y monitoreo",
            descripcion="Configuración completa en Proxmox",
            estado=EstadoContenido.PUBLICADO,
            precio_desde=Decimal("420.00"),
            costo_mano_obra=Decimal("220.00"),
        )

        # 1) Agente interno responde FAQ de pagos y devuelve canales inmediatos
        resp_faq = self.client.post(
            reverse("catalogo:agente_chat"),
            data={"mensaje": "¿Qué métodos de pago aceptan?", "seleccion": []},
            content_type="application/json",
        )
        self.assertEqual(resp_faq.status_code, 200)
        data_faq = resp_faq.json()
        self.assertIsNotNone(data_faq.get("faq"))
        self.assertEqual(data_faq["faq"]["id"], "metodos-pago")
        self.assertIn("Zelle", data_faq["respuesta"])
        self.assertTrue(
            any(c["clave"] == "whatsapp" and "wa.me/" in c["url"] for c in data_faq["canales_inmediatos"])
        )

        # 2) Agente interno recomienda Servicio publicado
        resp_serv = self.client.post(
            reverse("catalogo:agente_chat"),
            data={"mensaje": "Necesito despliegue en Proxmox", "seleccion": []},
            content_type="application/json",
        )
        self.assertEqual(resp_serv.status_code, 200)
        data_serv = resp_serv.json()
        self.assertTrue(any(s["nombre"] == servicio.titulo for s in data_serv["servicios"]))

        # 3) Portada muestra todas las redes activas en el menú flotante y chips FAQ
        home = self.client.get(reverse("inicio:principal"))
        self.assertEqual(home.status_code, 200)
        home_html = home.content.decode("utf-8")
        self.assertIn("Precios y pagos", home_html)
        self.assertIn("Tiempos de entrega", home_html)
        inicio_menu = home_html.index('data-chat-menu')
        fin_menu = home_html.index("</div>", inicio_menu)
        menu_html = home_html[inicio_menu:fin_menu]
        self.assertIn("Facebook", menu_html)
        self.assertIn("LinkedIn", menu_html)
        self.assertIn("Instagram", menu_html)
        self.assertIn("Telegram", menu_html)

        # 4) /servicios/, /servicios/<slug>/ y /contacto/ muestran FAQ y escritura directa
        lista_serv = self.client.get(reverse("servicios:lista"))
        self.assertContains(lista_serv, 'class="faq-section container"')

        det_serv = self.client.get(servicio.get_absolute_url())
        self.assertContains(det_serv, 'class="faq-section container"')
        self.assertContains(det_serv, "Escribir por WhatsApp")
        self.assertContains(det_serv, "Consultar este servicio")

        contacto_prefill = self.client.get(
            reverse("contacto:formulario"),
            {"asunto": f"Consulta: {servicio.titulo}"},
        )
        self.assertContains(contacto_prefill, 'class="faq-section container"')
        self.assertContains(contacto_prefill, f"Consulta: {servicio.titulo}")

        # 5) Panel de alertas expone los 5 agentes del sistema
        root = get_user_model().objects.create_superuser(
            username="root_agentes",
            email="root_agentes@example.com",
            password="RootPassword!2026",
        )
        self.client.force_login(root)
        panel_resp = self.client.get(reverse("panel:notificaciones_movil"))
        self.assertEqual(panel_resp.status_code, 200)
        self.assertEqual(len(panel_resp.context["agentes_sistema"]), 5)
        self.assertContains(panel_resp, "Estado integral de los agentes del sistema")

    def test_limpieza_urls_redes_sin_interferencia_agente_y_verificar_sistema(self):
        from io import StringIO
        from django.core.management import call_command
        from aplicaciones.contacto.canales import normalizar_url_red

        # 1) Limpieza de parámetros de rastreo en URLs de redes sociales
        tiktok_limpio = normalizar_url_red(
            "https://www.tiktok.com/@impulsodigital?_r=1&_t=ZS-9CX0NDeb4xs",
            "https://www.tiktok.com",
            prefijo_arroba=True,
        )
        self.assertEqual(tiktok_limpio, "https://www.tiktok.com/@impulsodigital")

        linkedin_limpio = normalizar_url_red(
            "https://www.linkedin.com/in/mauricio-demo?utm_source=share_via&utm_content=profile&utm_medium=member_android",
            "https://linkedin.com/in",
        )
        self.assertEqual(linkedin_limpio, "https://www.linkedin.com/in/mauricio-demo")

        wa_preservado = normalizar_url_red(
            "https://wa.me/584241337866?text=Hola%20mundo&utm_source=ig",
            "https://wa.me",
        )
        self.assertEqual(wa_preservado, "https://wa.me/584241337866?text=Hola+mundo")

        # 2) El agente no mezcla productos destacados de relleno al consultar servicio o FAQ
        Servicio.objects.create(
            titulo="Implementación en servidores Proxmox",
            resumen="Despliegue seguro",
            descripcion="Infraestructura Linux con Proxmox",
            estado=EstadoContenido.PUBLICADO,
        )
        r_serv = self.client.post(
            reverse("catalogo:agente_chat"),
            data='{"mensaje": "Necesito despliegue en Proxmox", "seleccion": []}',
            content_type="application/json",
        )
        self.assertEqual(r_serv.status_code, 200)
        d_serv = r_serv.json()
        self.assertGreaterEqual(len(d_serv["servicios"]), 1)
        self.assertTrue(any("Proxmox" in s["nombre"] for s in d_serv["servicios"]))
        self.assertEqual(d_serv["productos"], [])

        r_faq = self.client.post(
            reverse("catalogo:agente_chat"),
            data='{"mensaje": "¿Cuáles son los tiempos de entrega?", "seleccion": []}',
            content_type="application/json",
        )
        self.assertEqual(r_faq.status_code, 200)
        d_faq = r_faq.json()
        self.assertEqual(d_faq["faq"]["id"], "tiempos-entrega")
        self.assertEqual(d_faq["productos"], [])

        # 3) Comando verificar_sistema corre en modo estricto sin errores
        salida = StringIO()
        call_command("verificar_sistema", "--strict", stdout=salida)
        self.assertIn("0 errores", salida.getvalue())

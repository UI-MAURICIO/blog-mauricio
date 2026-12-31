from functools import wraps
from urllib.parse import quote

from django.contrib.auth.decorators import user_passes_test
from django.http import JsonResponse
from django.shortcuts import redirect
from django.urls import reverse
from django_otp import user_has_device

from .models import PerfilUsuario


def obtener_rol_usuario(usuario):
    if not usuario or not getattr(usuario, "is_authenticated", False):
        return ""
    if usuario.is_superuser:
        return PerfilUsuario.Rol.SUPERUSUARIO
    if usuario.is_staff:
        return PerfilUsuario.Rol.ADMINISTRADOR
    return PerfilUsuario.Rol.CLIENTE


def obtener_etiqueta_rol(usuario):
    rol = obtener_rol_usuario(usuario)
    return dict(PerfilUsuario.Rol.choices).get(rol, "Visitante")


def es_superusuario_root(usuario):
    return bool(
        usuario
        and usuario.is_authenticated
        and usuario.is_active
        and usuario.is_superuser
    )


def es_administrador_panel(usuario):
    """Permite el acceso al panel al Superusuario Root y a Administradores delegados."""
    return bool(
        usuario
        and usuario.is_authenticated
        and usuario.is_active
        and (usuario.is_superuser or usuario.is_staff)
    )


def es_cliente(usuario):
    return bool(
        usuario
        and usuario.is_authenticated
        and usuario.is_active
        and not usuario.is_superuser
        and not usuario.is_staff
    )


def _envolver_con_verificacion_otp(decorador_base):
    """Si la cuenta tiene 2FA TOTP confirmado, exige sesión verificada también en /panel/."""

    def decorador(vista):
        vista_protegida = decorador_base(vista)

        @wraps(vista)
        def envoltura(request, *args, **kwargs):
            usuario = getattr(request, "user", None)
            if (
                usuario
                and usuario.is_authenticated
                and usuario.is_active
                and (usuario.is_superuser or usuario.is_staff)
                and user_has_device(usuario, confirmed=True)
                and not getattr(usuario, "is_verified", lambda: False)()
            ):
                acepta_json = (
                    request.path.endswith("/api/")
                    or "application/json" in (request.headers.get("Accept") or "")
                )
                if acepta_json:
                    return JsonResponse(
                        {"error": "Verificación 2FA requerida."},
                        status=403,
                    )
                destino = reverse("panel:seguridad_2fa")
                siguiente = quote(request.get_full_path(), safe="/?=&")
                return redirect(f"{destino}?next={siguiente}")
            return vista_protegida(request, *args, **kwargs)

        return envoltura

    return decorador


administrador_panel_sin_otp_requerido = user_passes_test(
    es_administrador_panel,
    login_url="panel:login",
)

superusuario_requerido = _envolver_con_verificacion_otp(
    user_passes_test(
        es_superusuario_root,
        login_url="panel:login",
    )
)

administrador_panel_requerido = _envolver_con_verificacion_otp(
    user_passes_test(
        es_administrador_panel,
        login_url="panel:login",
    )
)

cliente_requerido = user_passes_test(
    es_cliente,
    login_url="usuarios:login",
)

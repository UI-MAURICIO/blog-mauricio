from django.conf import settings
from django.core.cache import cache
from django.http import JsonResponse
from django.shortcuts import render


# (prefijo_ruta, max_peticiones_post, ventana_segundos, clave_grupo)
REGLAS_POST = (
    ("/panel/iniciar-sesion/", 10, 300, "auth_panel"),
    ("/panel/seguridad/2fa/", 10, 300, "otp_panel"),
    ("/admin/login/", 10, 300, "auth_admin"),
    ("/cuenta/iniciar-sesion/", 10, 300, "auth_cliente"),
    ("/cuenta/registro/", 8, 600, "reg_cliente"),
    ("/contacto/", 15, 60, "contacto_post"),
    ("/pagos/checkout/", 20, 300, "pagos_checkout"),
    ("/catalogo/agente/", 40, 60, "agente_post"),
)


def _ip_cliente(request):
    cf_ip = (request.META.get("HTTP_CF_CONNECTING_IP") or "").strip()
    if cf_ip:
        return cf_ip[:64]
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return (request.META.get("REMOTE_ADDR") or "unknown")[:64]


class RateLimitMiddleware:
    """Protege logins, registro y formularios públicos contra fuerza bruta y spam.

    Usa el backend de caché configurado (LocMem en desarrollo, Redis en Proxmox).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method == "POST" and getattr(settings, "RATELIMIT_ENABLED", True):
            ruta = request.path
            for prefijo, limite, ventana, grupo in REGLAS_POST:
                if ruta == prefijo or ruta.startswith(prefijo):
                    if self._excedio_limite(request, grupo, limite, ventana):
                        return self._respuesta_bloqueo(request, ventana)
                    break
        return self.get_response(request)

    @staticmethod
    def _excedio_limite(request, grupo, limite, ventana):
        clave = f"rl:{grupo}:{_ip_cliente(request)}"
        try:
            if cache.add(clave, 1, timeout=ventana):
                return False
            actual = cache.incr(clave)
            return actual > limite
        except Exception:
            # Nunca tumbar la petición si el backend de caché está reiniciando
            return False

    @staticmethod
    def _respuesta_bloqueo(request, ventana):
        mensaje = (
            "Demasiados intentos en poco tiempo. Espera unos minutos antes de volver a intentarlo."
        )
        acepta_json = (
            "application/json" in (request.headers.get("Accept") or "")
            or request.headers.get("X-Requested-With") == "XMLHttpRequest"
            or request.path.startswith("/catalogo/agente/")
        )
        if acepta_json:
            resp = JsonResponse({"error": mensaje}, status=429)
        else:
            resp = render(
                request,
                "seguridad/bloqueo_temporal.html",
                {
                    "es_ratelimit": True,
                    "espera_segundos": ventana,
                    "mensaje_bloqueo": mensaje,
                },
                status=429,
            )
        resp["Retry-After"] = str(ventana)
        return resp

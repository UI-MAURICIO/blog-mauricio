from django.contrib.sitemaps.views import sitemap
from django.urls import include, path
from django.conf import settings
from django.conf.urls.static import static
from django.db import connection
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect
from django.templatetags.static import static as static_url

from config.admin_otp import otp_admin_site, sincronizar_registro_admin

from aplicaciones.inicio.sitemap import (
    PaginasPrincipalesSitemap,
    ProductosSitemap,
    ProyectosSitemap,
    PublicacionesSitemap,
    ServiciosSitemap,
)


def robots_txt(request):
    site_url = getattr(settings, "SITE_CANONICAL_URL", "").rstrip("/") or "https://impulsodigital.com.de"
    sitemap_url = f"{site_url}/sitemap.xml"
    contenido = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /admin/\n"
        "Disallow: /panel/\n"
        "Disallow: /cuenta/\n"
        "Disallow: /buscar/\n"
        "Disallow: /contacto/presupuesto/\n"
        "Disallow: /pagos/\n"
        f"Sitemap: {sitemap_url}\n"
    )
    return HttpResponse(contenido, content_type="text/plain")


def healthcheck(request):
    try:
        connection.ensure_connection()
    except Exception:
        return JsonResponse(
            {"status": "unhealthy"},
            status=503,
        )
    return JsonResponse({"status": "ok"})


def favicon_redirect(request):
    return redirect(static_url("images/logo-mauricio.jpeg"), permanent=True)


sincronizar_registro_admin()

urlpatterns = [
    path("admin/", otp_admin_site.urls),
    path("favicon.ico", favicon_redirect, name="favicon"),
    path("robots.txt", robots_txt, name="robots"),
    path("healthz/", healthcheck, name="healthcheck"),
    path(
        "sitemap.xml",
        sitemap,
        {
            "sitemaps": {
                "paginas": PaginasPrincipalesSitemap,
                "publicaciones": PublicacionesSitemap,
                "proyectos": ProyectosSitemap,
                "servicios": ServiciosSitemap,
                "productos": ProductosSitemap,
            }
        },
        name="django_sitemap",
    ),
    path("catalogo/", include("aplicaciones.catalogo.urls")),
    path("cuenta/", include("aplicaciones.usuarios.urls")),
    path("panel/", include("aplicaciones.panel.urls")),
    path("publicaciones/", include("aplicaciones.publicaciones.urls")),
    path("proyectos/", include("aplicaciones.proyectos.urls")),
    path("servicios/", include("aplicaciones.servicios.urls")),
    path("buscar/", include("aplicaciones.buscador.urls")),
    path("contacto/", include("aplicaciones.contacto.urls")),
    path("pagos/", include("aplicaciones.pagos.urls")),
    path("", include("aplicaciones.inicio.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

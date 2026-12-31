import json
import os

from django.conf import settings
from django.core.cache import cache
from django.templatetags.static import static

from aplicaciones.contacto.canales import obtener_redes_publicas
from aplicaciones.servicios.models import Servicio

from .models import Categoria, Producto


MENU_CATALOG_CACHE_KEY = "menu-catalogo-v1"
CART_SUGGESTIONS_CACHE_KEY = "carrito-sugerencias-v1"
NOINDEX_PREFIXES = ("/panel/", "/admin/", "/cuenta/", "/contacto/presupuesto/", "/pagos/", "/buscar/")

_ESTILO_IMAGEN_MAP = {
    "systems": "images/systems-dashboard.svg",
    "label": "images/vintage-label.svg",
    "digital": "images/digital-catalog.svg",
    "packaging": "images/packaging-system.svg",
}


def _obtener_sugerencias_carrito():
    if not settings.DEBUG:
        sugerencias = cache.get(CART_SUGGESTIONS_CACHE_KEY)
        if sugerencias is not None:
            return sugerencias

    sugerencias = []
    productos = (
        Producto.objects.filter(activo=True)
        .select_related("imagen")
        .order_by("-destacado", "orden", "nombre")[:3]
    )
    for producto in productos:
        if producto.imagen and producto.imagen.archivo:
            imagen = producto.imagen.archivo.url
        else:
            imagen = static(_ESTILO_IMAGEN_MAP.get(producto.estilo, "images/packaging-system.svg"))
        sugerencias.append(
            {
                "id": f"producto:{producto.slug}",
                "slug": producto.slug,
                "tipo": "producto",
                "etiqueta_tipo": "Producto",
                "nombre": producto.nombre,
                "precio_usd": f"{producto.precio_usd:.2f}",
                "mano_obra_usd": f"{producto.mano_obra_usd:.2f}",
                "modelo_cobro": producto.get_modelo_cobro_display(),
                "url": producto.get_absolute_url(),
                "imagen": imagen,
            }
        )

    servicios = Servicio.objects.filter(estado="publicado").order_by(
        "-fecha_publicacion", "-creado"
    )[:2]
    servicio_img = static("images/systems-dashboard.svg")
    for servicio in servicios:
        sugerencias.append(
            {
                "id": f"servicio:{servicio.slug}",
                "slug": servicio.slug,
                "tipo": "servicio",
                "etiqueta_tipo": "Servicio",
                "nombre": servicio.titulo,
                "precio_usd": f"{servicio.precio_usd:.2f}",
                "mano_obra_usd": f"{servicio.mano_obra_usd:.2f}",
                "modelo_cobro": servicio.get_modelo_cobro_display(),
                "url": servicio.get_absolute_url(),
                "imagen": servicio_img,
            }
        )

    if not settings.DEBUG:
        cache.set(CART_SUGGESTIONS_CACHE_KEY, sugerencias, 120)
    return sugerencias


def menu_catalogo(request):
    categorias = cache.get(MENU_CATALOG_CACHE_KEY)
    if categorias is None:
        categorias = list(
            Categoria.objects.filter(productos__activo=True)
            .distinct()
            .values("nombre", "slug")[:8]
        )
        cache.set(MENU_CATALOG_CACHE_KEY, categorias)
    site_url = getattr(settings, "SITE_CANONICAL_URL", "https://impulsodigital.com.de").rstrip("/")
    ruta = getattr(request, "path", "/") or "/"
    studio_whatsapp_url, studio_redes_sociales = obtener_redes_publicas()
    og_image_url = f"{site_url}{static('images/og-impulso-digital.jpg')}?v=1"
    logo_url = f"{site_url}{static('images/logo-mauricio.jpeg')}"

    same_as = []
    public_email = ""
    for red in studio_redes_sociales:
        url = (red.get("url") or "").strip()
        if url.startswith("mailto:"):
            public_email = url.removeprefix("mailto:").strip()
        elif url.startswith(("https://", "http://")):
            same_as.append(url)

    org_node = {
        "@type": "Organization",
        "@id": f"{site_url}/#organization",
        "name": "Impulso Digital",
        "url": f"{site_url}/",
        "logo": {
            "@type": "ImageObject",
            "url": logo_url,
        },
        "image": og_image_url,
        "founder": {
            "@type": "Person",
            "name": "Mauricio Arguinzones",
        },
        "contactPoint": {
            "@type": "ContactPoint",
            "contactType": "customer service",
            "availableLanguage": ["Spanish"],
            "url": f"{site_url}/contacto/",
        },
    }
    if same_as:
        org_node["sameAs"] = same_as
    if public_email:
        org_node["email"] = public_email
        org_node["contactPoint"]["email"] = public_email

    schema_graph = {
        "@context": "https://schema.org",
        "@graph": [
            org_node,
            {
                "@type": "WebSite",
                "@id": f"{site_url}/#website",
                "name": "Impulso Digital",
                "url": f"{site_url}/",
                "inLanguage": "es",
                "publisher": {"@id": f"{site_url}/#organization"},
                "potentialAction": {
                    "@type": "SearchAction",
                    "target": f"{site_url}/buscar/?q={{search_term_string}}",
                    "query-input": "required name=search_term_string",
                },
            },
        ],
    }
    seo_org_schema_json = (
        json.dumps(schema_graph, ensure_ascii=False)
        .replace("</", "<\\/")
        .replace("<!--", "<\\!--")
    )

    return {
        "categorias_catalogo": categorias,
        "carrito_sugerencias": _obtener_sugerencias_carrito(),
        "studio_whatsapp_url": studio_whatsapp_url,
        "studio_redes_sociales": studio_redes_sociales,
        "seo_site_url": site_url,
        "seo_canonical_url": f"{site_url}{ruta}",
        "seo_og_image_url": og_image_url,
        "seo_logo_url": logo_url,
        "seo_org_schema_json": seo_org_schema_json,
        "seo_google_site_verification": os.getenv("GOOGLE_SITE_VERIFICATION", "").strip(),
        "seo_noindex": ruta.startswith(NOINDEX_PREFIXES),
    }

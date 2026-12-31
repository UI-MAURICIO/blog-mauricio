"""Integración opcional de Google Gemini API (SDK google-genai) para el asistente del catálogo."""

import json
import logging

from django.conf import settings


logger = logging.getLogger(__name__)

INSTRUCCION_SISTEMA = (
    "Eres el asistente comercial de Impulso Digital (diseño de packaging, "
    "sistemas empresariales, ERP/CRM, tiendas y automatizaciones a medida). "
    "Responde en español claro, breve (máximo 3 frases) y útil. "
    "Recomienda únicamente slugs exactos presentes en el catálogo proporcionado; "
    "nunca inventes precios, URLs ni productos inexistentes. "
    "Si el cliente ya tiene soluciones seleccionadas, tómalas en cuenta y sugiérele "
    "el siguiente paso hacia el cotizador o contacto."
)

ESQUEMA_RESPUESTA = {
    "type": "object",
    "properties": {
        "respuesta": {
            "type": "string",
            "description": "Respuesta breve y cordial en español para el visitante.",
        },
        "slugs_recomendados": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Hasta 4 slugs exactos del catálogo que mejor resuelven la consulta.",
        },
    },
    "required": ["respuesta", "slugs_recomendados"],
}


def serializar_producto_agente(producto):
    return {
        "nombre": producto.nombre,
        "url": producto.get_absolute_url(),
        "categoria": producto.categoria.nombre if producto.categoria else "A medida",
        "resumen": producto.resumen,
    }


def consultar_agente_gemini(
    mensaje,
    productos_catalogo,
    seleccion_nombres,
    servicios_catalogo=None,
):
    """Consulta Gemini Interactions API y devuelve respuesta estructurada o None si no aplica."""
    api_key = (getattr(settings, "GEMINI_API_KEY", "") or "").strip()
    if not api_key:
        return None

    try:
        from google import genai
    except ImportError:
        logger.warning("Paquete google-genai no instalado; usando motor local del catálogo.")
        return None

    modelo = (getattr(settings, "GEMINI_MODEL", "gemini-3.8-flash") or "gemini-3.8-flash").strip()
    timeout_ms = int(getattr(settings, "GEMINI_TIMEOUT_MS", 12000) or 12000)

    productos_por_slug = {p.slug: p for p in productos_catalogo}
    catalogo_resumen = [
        {
            "slug": p.slug,
            "nombre": p.nombre,
            "categoria": p.categoria.nombre if p.categoria else "A medida",
            "precio_usd": f"{p.precio_usd:.2f}",
            "resumen": p.resumen[:200],
        }
        for p in productos_catalogo
    ]
    servicios_resumen = [
        {
            "slug": s.slug,
            "titulo": s.titulo,
            "modalidad": s.get_modalidad_display(),
            "precio_usd": f"{s.precio_usd:.2f}",
        }
        for s in (servicios_catalogo or [])[:15]
    ]

    from .agente_faq import PREGUNTAS_FRECUENTES

    faq_resumen = [
        {"pregunta": f["pregunta"], "respuesta": f["respuesta"][:180]}
        for f in PREGUNTAS_FRECUENTES[:6]
    ]

    entrada = (
        f"Consulta del cliente: {mensaje}\n"
        f"Selección actual en carrito: {', '.join(seleccion_nombres[:5]) or 'Ninguna'}\n"
        f"Catálogo disponible (JSON): {json.dumps(catalogo_resumen, ensure_ascii=False)}\n"
        f"Servicios disponibles (JSON): {json.dumps(servicios_resumen, ensure_ascii=False)}\n"
        f"Preguntas frecuentes (JSON): {json.dumps(faq_resumen, ensure_ascii=False)}"
    )

    try:
        client = genai.Client(
            api_key=api_key,
            http_options={"timeout": timeout_ms},
        )
        interaction = client.interactions.create(
            model=modelo,
            system_instruction=INSTRUCCION_SISTEMA,
            input=entrada,
            store=False,
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": ESQUEMA_RESPUESTA,
            },
        )
        texto = (getattr(interaction, "output_text", None) or "").strip()
        if not texto:
            return None
        datos = json.loads(texto)
        if not isinstance(datos, dict):
            return None
    except Exception:
        logger.warning("Gemini API no disponible para /catalogo/agente/; usando respaldo local.", exc_info=True)
        return None

    respuesta = str(datos.get("respuesta") or "").strip()[:800]
    if not respuesta:
        return None

    slugs_raw = datos.get("slugs_recomendados") or []
    coincidencias = []
    vistos = set()
    if isinstance(slugs_raw, list):
        for slug in slugs_raw:
            slug_limpio = str(slug or "").strip()
            if slug_limpio in productos_por_slug and slug_limpio not in vistos:
                vistos.add(slug_limpio)
                coincidencias.append(serializar_producto_agente(productos_por_slug[slug_limpio]))
            if len(coincidencias) >= 4:
                break

    return {
        "respuesta": respuesta,
        "productos": coincidencias,
        "motor": "gemini",
    }

"""Base de preguntas frecuentes (FAQ), canales inmediatos y diagnóstico de agentes."""

import unicodedata
from urllib.parse import quote

from django.conf import settings
from django.urls import reverse

from aplicaciones.contacto.alertas import estado_canales_alerta
from aplicaciones.contacto.canales import construir_url_whatsapp, obtener_redes_publicas


PREGUNTAS_FRECUENTES = (
    {
        "id": "precios-presupuestos",
        "categoria": "Precios y cotización",
        "pregunta": "¿Cómo se calculan los precios y presupuestos en USD?",
        "respuesta": (
            "Todos los productos y servicios muestran su precio base en dólares (USD) "
            "y mano de obra estimada. Desde el cajón de Selección o en /contacto/#presupuesto "
            "puedes combinar soluciones, elegir modalidad (llave en mano, por fases, mensual o MVP) "
            "y obtener el total estimado con anticipo al instante."
        ),
        "palabras_clave": (
            "precio",
            "precios",
            "costo",
            "costos",
            "cuanto cuesta",
            "presupuesto",
            "cotizar",
            "cotizacion",
            "dolar",
            "dolares",
            "usd",
            "tarifa",
            "anticipo",
        ),
    },
    {
        "id": "metodos-pago",
        "categoria": "Pagos",
        "pregunta": "¿Qué métodos de pago aceptan?",
        "respuesta": (
            "Aceptamos Zelle, Pago Móvil, transferencia bancaria, PayPal, Stripe (tarjeta) "
            "y Ubii Pagos según la disponibilidad configurada en tu presupuesto. "
            "Cada pago registrado genera un comprobante protegido y seguimiento desde tu cuenta."
        ),
        "palabras_clave": (
            "pago",
            "pagos",
            "pagar",
            "metodo de pago",
            "metodos de pago",
            "zelle",
            "pago movil",
            "paypal",
            "stripe",
            "ubii",
            "transferencia",
            "tarjeta",
            "cobro",
            "factura",
        ),
    },
    {
        "id": "tiempos-entrega",
        "categoria": "Plazos",
        "pregunta": "¿Cuáles son los tiempos de entrega y modalidades de trabajo?",
        "respuesta": (
            "Los tiempos dependen del alcance y urgencia: un diseño de etiquetas o identidad "
            "suele entregarse en días, mientras que un sistema empresarial o ERP/CRM se planifica "
            "por hitos visibles. Trabajamos en modalidad remota, presencial o híbrida."
        ),
        "palabras_clave": (
            "tiempo",
            "tiempos",
            "entrega",
            "entregas",
            "plazo",
            "plazos",
            "cuanto tarda",
            "cuanto demora",
            "urgente",
            "urgencia",
            "cronograma",
            "modalidad",
            "remoto",
            "presencial",
            "hibrido",
        ),
    },
    {
        "id": "servicios-disponibles",
        "categoria": "Servicios",
        "pregunta": "¿Qué servicios profesionales ofrecen?",
        "respuesta": (
            "Ofrecemos desarrollo e integración de sistemas a medida, identidad visual y "
            "estrategia de marca, producción de contenido editorial/multimedia, e implementación "
            "en servidores o Proxmox. Puedes escribirnos directo desde cada servicio o sumarlo "
            "al carrito para cotizarlo."
        ),
        "palabras_clave": (
            "que servicios",
            "servicios ofrecen",
            "servicio ofrecen",
            "servicios disponibles",
            "ver servicios",
            "tipos de servicios",
            "que hacen",
            "a que se dedican",
        ),
    },
    {
        "id": "carrito-cotizador",
        "categoria": "Proceso",
        "pregunta": "¿Cómo uso el carrito de Selección y el cotizador?",
        "respuesta": (
            "Pulsa «+ Añadir» en cualquier producto, servicio o dentro del cajón Selección "
            "para sumar opciones. Allí ajustas cantidades y el modelo de negocio, y luego "
            "pasas a «Preparar presupuesto completo» para detallar tu contenido y recibir "
            "un folio oficial con chat en vivo."
        ),
        "palabras_clave": (
            "carrito",
            "seleccion",
            "como funciona",
            "como contrato",
            "como empezar",
            "empezar proyecto",
            "iniciar proyecto",
            "contratar",
            "como pido",
            "solicitar",
        ),
    },
    {
        "id": "redes-atencion-inmediata",
        "categoria": "Contacto y redes",
        "pregunta": "¿Cómo obtengo respuesta inmediata por WhatsApp o redes sociales?",
        "respuesta": (
            "Puedes escribirnos en un toque por WhatsApp, Telegram, Instagram, Facebook, "
            "TikTok, LinkedIn, YouTube o correo desde el botón flotante de contacto y el pie "
            "de página. Cada solicitud y mensaje del chat dispara alertas instantáneas al equipo."
        ),
        "palabras_clave": (
            "whatsapp",
            "telegram",
            "instagram",
            "facebook",
            "tiktok",
            "linkedin",
            "youtube",
            "redes",
            "red social",
            "redes sociales",
            "contacto",
            "contactar",
            "hablar con alguien",
            "humano",
            "asesor",
            "soporte",
            "atencion",
            "horario",
            "telefono",
            "correo",
            "email",
        ),
    },
)


def _normalizar_texto(texto):
    base = unicodedata.normalize("NFKD", str(texto or "").lower())
    return "".join(ch for ch in base if not unicodedata.combining(ch))


def buscar_respuesta_faq(mensaje):
    """Devuelve la pregunta frecuente más relevante o None si la consulta es de catálogo."""
    norm = _normalizar_texto(mensaje).strip()
    if not norm:
        return None

    mejor_faq = None
    mejor_puntaje = 0
    for faq in PREGUNTAS_FRECUENTES:
        puntaje = 0
        for clave in faq["palabras_clave"]:
            clave_norm = _normalizar_texto(clave)
            if " " in clave_norm:
                if clave_norm in norm:
                    puntaje += 3
            elif clave_norm in norm.split():
                puntaje += 2
            elif len(clave_norm) >= 5 and clave_norm in norm:
                puntaje += 1
        if puntaje > mejor_puntaje:
            mejor_puntaje = puntaje
            mejor_faq = faq

    if mejor_faq and mejor_puntaje >= 2:
        return {
            "id": mejor_faq["id"],
            "categoria": mejor_faq["categoria"],
            "pregunta": mejor_faq["pregunta"],
            "respuesta": mejor_faq["respuesta"],
        }
    return None


def construir_canales_inmediatos(mensaje="", titulo_contexto=""):
    """Construye enlaces directos a WhatsApp prellenado, redes activas y cotizador."""
    wa_base, redes = obtener_redes_publicas()
    canales = []

    texto_wa = "Hola Impulso Digital, necesito información"
    if titulo_contexto:
        texto_wa += f" sobre «{titulo_contexto[:80]}»"
    elif mensaje:
        texto_wa += f": {mensaje[:140]}"
    texto_wa += "."

    # WhatsApp con mensaje prellenado contextual
    numero_wa = ""
    if wa_base and "wa.me/" in wa_base:
        numero_wa = wa_base.split("wa.me/", 1)[1].split("?", 1)[0]
    wa_contextual = (
        construir_url_whatsapp(numero_wa, texto_wa) if numero_wa else wa_base
    )
    if wa_contextual:
        canales.append(
            {
                "clave": "whatsapp",
                "nombre": "WhatsApp",
                "url": wa_contextual,
                "externo": True,
            }
        )

    for red in redes:
        if red["clave"] in {"whatsapp", "correo"}:
            continue
        if len(canales) >= 4:
            break
        canales.append(
            {
                "clave": red["clave"],
                "nombre": red["nombre"],
                "url": red["url"],
                "externo": True,
            }
        )

    asunto_qs = f"?asunto={quote(('Consulta: ' + titulo_contexto)[:120])}" if titulo_contexto else ""
    canales.append(
        {
            "clave": "cotizador",
            "nombre": "Cotizar ahora",
            "url": f"{reverse('contacto:formulario')}{asunto_qs}#presupuesto",
            "externo": False,
        }
    )
    return canales


def diagnosticar_agentes_sistema():
    """Devuelve el estado verídico de todos los agentes integrados en el portal."""
    gemini_activo = bool((getattr(settings, "GEMINI_API_KEY", "") or "").strip())
    gemini_modelo = (getattr(settings, "GEMINI_MODEL", "gemini-3.8-flash") or "gemini-3.8-flash").strip()
    alertas = estado_canales_alerta()
    wa_url, redes = obtener_redes_publicas()

    canales_alerta_activos = [
        nombre
        for clave, nombre in (
            ("whatsapp_cloud", "WhatsApp Cloud"),
            ("whatsapp_callmebot", "CallMeBot"),
            ("telegram", "Telegram"),
            ("ntfy", "ntfy"),
            ("webhook", "Webhook"),
            ("smtp", "Correo SMTP"),
        )
        if alertas.get(clave)
    ]

    nombres_redes = [r["nombre"] for r in redes]

    return [
        {
            "id": "agente_interno_faq",
            "nombre": "Agente Comercial Interno + FAQ",
            "ruta": "/catalogo/agente/",
            "estado": "activo" if gemini_activo else "respaldo",
            "etiqueta_estado": (
                f"IA Gemini activa ({gemini_modelo})"
                if gemini_activo
                else "Motor local + FAQ activo"
            ),
            "detalle": (
                "Responde dudas frecuentes, recomienda productos y servicios en USD "
                "y deriva a redes sociales con mensaje prellenado."
                + (
                    ""
                    if gemini_activo
                    else " Agrega GEMINI_API_KEY en .env para activar respuestas generativas."
                )
            ),
        },
        {
            "id": "agente_alertas_moviles",
            "nombre": "Agente de Alertas Móviles Instantáneas",
            "ruta": "/panel/alertas-movil/",
            "estado": "activo" if alertas["alguno_movil_activo"] or alertas["smtp"] else "pendiente",
            "etiqueta_estado": (
                f"{len(canales_alerta_activos)} canal(es) activo(s)"
                if canales_alerta_activos
                else "Pendiente de credenciales"
            ),
            "detalle": (
                f"Canales conectados: {', '.join(canales_alerta_activos)}."
                if canales_alerta_activos
                else "Configura WhatsApp Cloud, CallMeBot, Telegram, ntfy o SMTP en .env."
            ),
        },
        {
            "id": "agente_redes_sociales",
            "nombre": "Agente de Redes y Respuesta Inmediata",
            "ruta": "Botón flotante + Pie + Servicios",
            "estado": "activo" if (wa_url or redes) else "pendiente",
            "etiqueta_estado": (
                f"{len(nombres_redes)} canal(es) público(s)"
                if nombres_redes
                else "Sin redes configuradas"
            ),
            "detalle": (
                f"Enlaces activos en toda la web y mensajes prellenados: {', '.join(nombres_redes)}."
                if nombres_redes
                else "Completa los enlaces de redes sociales en este panel."
            ),
        },
        {
            "id": "agente_chat_b2b",
            "nombre": "Agente de Chat B2B en Tiempo Real",
            "ruta": "/cuenta/ ↔ /panel/contacto/",
            "estado": "activo",
            "etiqueta_estado": "Operativo en vivo",
            "detalle": (
                "Sincronización automática cada 2.5 s entre clientes autenticados y el equipo, "
                "con estado de lectura y alertas instantáneas."
            ),
        },
        {
            "id": "agente_cotizador_pagos",
            "nombre": "Agente de Cotizador USD y Pagos",
            "ruta": "/contacto/ + /pagos/",
            "estado": "activo",
            "etiqueta_estado": "Operativo en USD",
            "detalle": (
                "Combina productos y servicios desde el carrito Selección, calcula mano de obra "
                "y anticipo según modelo de negocio y genera folio oficial con recibo."
            ),
        },
    ]

import logging
import re
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit

from django.conf import settings
from django.core.mail import EmailMessage
from django.urls import reverse
from django.utils import timezone

from .alertas import despachar_alerta_movil_bg


logger = logging.getLogger(__name__)


def normalizar_numero_whatsapp(numero):
    digitos = re.sub(r"\D+", "", str(numero or ""))
    return digitos if len(digitos) >= 8 else ""


def construir_url_whatsapp(numero, texto=""):
    digitos = normalizar_numero_whatsapp(numero)
    if not digitos:
        return ""
    base = f"https://wa.me/{digitos}"
    if texto:
        return f"{base}?text={quote(texto)}"
    return base


def construir_url_red_social(valor):
    texto = (valor or "").strip()
    if not texto:
        return ""
    if texto.startswith(("https://", "http://")):
        return texto
    if texto.startswith("@") and len(texto) > 1:
        handle = re.sub(r"[^A-Za-z0-9._-]", "", texto[1:])
        return f"https://instagram.com/{handle}" if handle else ""
    return ""


_PARAMS_RASTREO = frozenset({"_r", "_t", "igsh", "fbclid", "si"})


def _limpiar_params_rastreo(url):
    partes = urlsplit(url)
    if not partes.query:
        return url
    filtrados = [
        (clave, valor)
        for clave, valor in parse_qsl(partes.query, keep_blank_values=True)
        if not clave.lower().startswith("utm_") and clave.lower() not in _PARAMS_RASTREO
    ]
    return urlunsplit((partes.scheme, partes.netloc, partes.path, urlencode(filtrados), partes.fragment))


def normalizar_url_red(valor, base_url, prefijo_arroba=False):
    """Convierte un @usuario, dominio sin esquema o URL en enlace HTTPS seguro."""
    texto = (valor or "").strip()
    if not texto:
        return ""
    if texto.startswith(("https://", "http://")):
        return _limpiar_params_rastreo(texto)
    dominios_conocidos = (
        "t.me/",
        "telegram.me/",
        "instagram.com/",
        "www.instagram.com/",
        "facebook.com/",
        "www.facebook.com/",
        "m.me/",
        "tiktok.com/",
        "www.tiktok.com/",
        "linkedin.com/",
        "www.linkedin.com/",
        "youtube.com/",
        "www.youtube.com/",
        "youtu.be/",
        "x.com/",
        "twitter.com/",
    )
    if texto.lower().startswith(dominios_conocidos):
        return f"https://{texto}"
    limpio = texto.lstrip("@").strip()
    limpio = re.sub(r"[^A-Za-z0-9._/-]", "", limpio).strip("/")
    if not limpio:
        return ""
    if prefijo_arroba:
        return f"{base_url.rstrip('/')}/@{limpio}"
    return f"{base_url.rstrip('/')}/{limpio}"


def obtener_redes_publicas():
    """Construye la lista ordenada de redes sociales activas del sitio."""
    from .models import ConfiguracionRedes

    try:
        cfg = ConfiguracionRedes.objects.filter(pk=1).first()
    except Exception:
        cfg = None

    wa_num = (
        (cfg.whatsapp_numero.strip() if cfg and cfg.whatsapp_numero else "")
        or getattr(settings, "STUDIO_WHATSAPP_NUMBER", "")
    )
    wa_msg = (
        (cfg.whatsapp_mensaje.strip() if cfg and cfg.whatsapp_mensaje else "")
        or "Hola, quiero información sobre sus servicios."
    )
    ig_val = (cfg.instagram if cfg and cfg.instagram else "") or getattr(
        settings, "STUDIO_SOCIAL_INSTAGRAM", ""
    )
    tg_val = (cfg.telegram if cfg and cfg.telegram else "") or getattr(
        settings, "STUDIO_SOCIAL_TELEGRAM", ""
    )
    fb_val = (cfg.facebook if cfg and cfg.facebook else "") or getattr(
        settings, "STUDIO_SOCIAL_FACEBOOK", ""
    )
    tt_val = (cfg.tiktok if cfg and cfg.tiktok else "") or getattr(
        settings, "STUDIO_SOCIAL_TIKTOK", ""
    )
    li_val = (cfg.linkedin if cfg and cfg.linkedin else "") or getattr(
        settings, "STUDIO_SOCIAL_LINKEDIN", ""
    )
    yt_val = (cfg.youtube if cfg and cfg.youtube else "") or getattr(
        settings, "STUDIO_SOCIAL_YOUTUBE", ""
    )
    x_val = (cfg.x_twitter if cfg and cfg.x_twitter else "") or getattr(
        settings, "STUDIO_SOCIAL_X", ""
    )
    correo_val = (cfg.correo_publico if cfg and cfg.correo_publico else "") or getattr(
        settings, "CONTACTO_NOTIFICACION_EMAIL", ""
    )

    canales = []
    wa_url = construir_url_whatsapp(wa_num, wa_msg)
    if wa_url:
        canales.append({"clave": "whatsapp", "nombre": "WhatsApp", "url": wa_url, "externo": True})

    especificaciones = (
        ("instagram", "Instagram", ig_val, "https://instagram.com", False),
        ("telegram", "Telegram", tg_val, "https://t.me", False),
        ("facebook", "Facebook", fb_val, "https://facebook.com", False),
        ("tiktok", "TikTok", tt_val, "https://www.tiktok.com", True),
        ("linkedin", "LinkedIn", li_val, "https://linkedin.com/in", False),
        ("youtube", "YouTube", yt_val, "https://youtube.com", True),
        ("x", "X", x_val, "https://x.com", False),
    )
    for clave, nombre, valor, base, arroba in especificaciones:
        url = normalizar_url_red(valor, base, prefijo_arroba=arroba)
        if url:
            canales.append({"clave": clave, "nombre": nombre, "url": url, "externo": True})

    if correo_val and "@" in correo_val:
        canales.append(
            {
                "clave": "correo",
                "nombre": "Correo",
                "url": f"mailto:{correo_val.strip()}",
                "externo": False,
            }
        )
    return wa_url, canales


def url_whatsapp_hacia_cliente(solicitud):
    if not solicitud.telefono_whatsapp:
        return ""
    producto_txt = f" sobre {solicitud.producto.nombre}" if solicitud.producto_id else ""
    texto = (
        f"Hola {solicitud.nombre}, te escribimos de Impulso Digital "
        f"en seguimiento a tu consulta «{solicitud.asunto}»{producto_txt}."
    )
    return construir_url_whatsapp(solicitud.telefono_whatsapp, texto)


def url_whatsapp_hacia_estudio(solicitud):
    numero = getattr(settings, "STUDIO_WHATSAPP_NUMBER", "")
    if not numero:
        return ""
    producto_txt = f" (Catálogo: {solicitud.producto.nombre})" if solicitud.producto_id else ""
    texto = (
        f"Hola, soy {solicitud.nombre}. Doy seguimiento a mi solicitud "
        f"#{solicitud.pk}: {solicitud.asunto}{producto_txt}."
    )
    return construir_url_whatsapp(numero, texto)


def _url_absoluta_panel_solicitud(solicitud):
    base = getattr(settings, "SITE_CANONICAL_URL", "").strip().rstrip("/")
    ruta = reverse("panel:mensaje_contacto_detalle", kwargs={"pk": solicitud.pk})
    return f"{base}{ruta}" if base else ruta


def notificar_nueva_solicitud(solicitud):
    producto_linea = (
        f"Solución consultada: {solicitud.producto.nombre}\n"
        if solicitud.producto_id
        else ""
    )
    cuerpo = (
        f"Nueva solicitud recibida (#{solicitud.pk})\n\n"
        f"Cliente: {solicitud.nombre}\n"
        f"Correo: {solicitud.correo}\n"
        f"WhatsApp: {solicitud.telefono_whatsapp or 'No indicado'}\n"
        f"Red social: {solicitud.red_social or 'No indicada'}\n"
        f"Canal preferido: {solicitud.get_canal_preferido_display()}\n"
        f"{producto_linea}"
        f"Asunto: {solicitud.asunto}\n\n"
        f"{solicitud.mensaje}\n"
    )
    enlace_panel = _url_absoluta_panel_solicitud(solicitud)
    wa_cliente = url_whatsapp_hacia_cliente(solicitud)
    cuerpo_movil = (
        f"Cliente: {solicitud.nombre} ({solicitud.correo})\n"
        f"WhatsApp: {solicitud.telefono_whatsapp or 'No indicado'}\n"
        f"Asunto: {solicitud.asunto}\n"
        f"Mensaje: {solicitud.mensaje[:320]}"
    )
    if wa_cliente:
        cuerpo_movil += f"\nResponder por WhatsApp: {wa_cliente}"

    alertas_movil = despachar_alerta_movil_bg(
        "nueva_solicitud",
        f"Nueva solicitud #{solicitud.pk} · Impulso Digital",
        cuerpo_movil,
        enlace=enlace_panel,
        metadatos={
            "solicitud_id": solicitud.pk,
            "cliente": solicitud.nombre,
            "correo": solicitud.correo,
            "whatsapp": solicitud.telefono_whatsapp,
        },
    )

    destinatario = getattr(settings, "CONTACTO_NOTIFICACION_EMAIL", "").strip()
    enviado_correo = False
    if destinatario:
        try:
            correo = EmailMessage(
                subject=f"[Nueva solicitud #{solicitud.pk}] {solicitud.asunto}",
                body=cuerpo,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[destinatario],
                reply_to=[solicitud.correo] if solicitud.correo else None,
            )
            enviado_correo = bool(correo.send(fail_silently=True))
        except Exception:
            logger.exception("Error enviando notificación de solicitud #%s", solicitud.pk)
    return enviado_correo or any(alertas_movil.values())


def notificar_mensaje_cliente(solicitud, respuesta):
    """Notifica al teléfono, WhatsApp y correo del estudio cuando un cliente escribe en el chat."""
    enlace_panel = _url_absoluta_panel_solicitud(solicitud)
    wa_cliente = url_whatsapp_hacia_cliente(solicitud)
    cuerpo_movil = (
        f"Cliente: {solicitud.nombre}\n"
        f"Hilo #{solicitud.pk}: {solicitud.asunto}\n"
        f"Mensaje: {respuesta.cuerpo[:400]}"
    )
    if wa_cliente:
        cuerpo_movil += f"\nWhatsApp cliente: {wa_cliente}"

    alertas_movil = despachar_alerta_movil_bg(
        "mensaje_cliente",
        f"Nuevo mensaje en chat #{solicitud.pk} · {solicitud.nombre}",
        cuerpo_movil,
        enlace=enlace_panel,
        metadatos={
            "solicitud_id": solicitud.pk,
            "respuesta_id": respuesta.pk,
            "cliente": solicitud.nombre,
            "whatsapp": solicitud.telefono_whatsapp,
        },
    )

    destinatario = getattr(settings, "CONTACTO_NOTIFICACION_EMAIL", "").strip()
    enviado_correo = False
    if destinatario:
        try:
            correo = EmailMessage(
                subject=f"[Chat #{solicitud.pk}] Nuevo mensaje de {solicitud.nombre}",
                body=f"{cuerpo_movil}\n\nAbrir conversación en el panel:\n{enlace_panel}\n",
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[destinatario],
                reply_to=[solicitud.correo] if solicitud.correo else None,
            )
            enviado_correo = bool(correo.send(fail_silently=True))
        except Exception:
            logger.exception("Error enviando aviso de chat cliente #%s", solicitud.pk)
    return enviado_correo or any(alertas_movil.values())


def notificar_respuesta_equipo(solicitud, respuesta):
    if not solicitud.correo:
        return False
    cuerpo = (
        f"Hola {solicitud.nombre},\n\n"
        f"Hemos respondido a tu consulta «{solicitud.asunto}» (#{solicitud.pk}):\n\n"
        f"{respuesta.cuerpo}\n\n"
        f"Puedes responder directamente desde tu espacio de cliente o por este correo.\n"
        f"— Impulso Digital"
    )
    try:
        correo = EmailMessage(
            subject=f"Re: {solicitud.asunto} (#{solicitud.pk})",
            body=cuerpo,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[solicitud.correo],
        )
        enviado = bool(correo.send(fail_silently=True))
        if enviado and not respuesta.enviado_por_correo:
            respuesta.enviado_por_correo = True
            respuesta.save(update_fields=["enviado_por_correo"])
        return enviado
    except Exception:
        logger.exception("Error enviando respuesta por correo #%s", solicitud.pk)
        return False


def notificar_acuse_cliente(solicitud):
    """Envía un acuse inmediato por correo SMTP cuando está configurado."""
    if not solicitud.correo or not (getattr(settings, "EMAIL_HOST", "") or "").strip():
        return False

    wa_url, redes = obtener_redes_publicas()
    enlaces = []
    if wa_url:
        enlaces.append(f"WhatsApp: {wa_url}")
    for red in redes:
        if red["clave"] in {"telegram", "instagram"}:
            enlaces.append(f"{red['nombre']}: {red['url']}")
    bloque_redes = ("\n".join(enlaces) + "\n\n") if enlaces else ""

    cuerpo = (
        f"Hola {solicitud.nombre},\n\n"
        f"Recibimos tu solicitud #{solicitud.pk} sobre «{solicitud.asunto}».\n"
        "Nuestro equipo ya fue alertado y te responderá a la brevedad.\n\n"
        "Si necesitas atención inmediata, escríbenos por nuestros canales directos:\n"
        f"{bloque_redes}"
        "— Impulso Digital"
    )
    try:
        correo = EmailMessage(
            subject=f"Recibimos tu solicitud #{solicitud.pk} · Impulso Digital",
            body=cuerpo,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[solicitud.correo],
        )
        return bool(correo.send(fail_silently=True))
    except Exception:
        logger.exception("Error enviando acuse inmediato al cliente #%s", solicitud.pk)
        return False


def serializar_respuesta(respuesta):
    if respuesta.origen == "cliente":
        autor_nombre = (
            (respuesta.autor.get_full_name().strip() or respuesta.autor.username)
            if respuesta.autor_id
            else respuesta.solicitud.nombre
        )
    else:
        autor_nombre = (
            (respuesta.autor.get_full_name().strip() or respuesta.autor.username)
            if respuesta.autor_id
            else "Equipo Impulso Digital"
        )
    partes = [p for p in autor_nombre.split() if p]
    iniciales = "".join(p[0] for p in partes[:2]).upper() if partes else "ID"
    creado_local = timezone.localtime(respuesta.creado)
    leido_local = timezone.localtime(respuesta.leido_en) if respuesta.leido_en else None
    return {
        "id": respuesta.pk,
        "origen": respuesta.origen,
        "origen_label": respuesta.get_origen_display(),
        "autor": autor_nombre,
        "iniciales": iniciales,
        "cuerpo": respuesta.cuerpo,
        "canal_entrega": respuesta.canal_entrega,
        "canal_label": respuesta.get_canal_entrega_display(),
        "enviado_por_correo": bool(respuesta.enviado_por_correo),
        "leido": bool(respuesta.leido_en),
        "leido_fmt": leido_local.strftime("%H:%M") if leido_local else "",
        "creado_iso": creado_local.isoformat(),
        "creado_fmt": creado_local.strftime("%d/%m/%Y %H:%M"),
    }

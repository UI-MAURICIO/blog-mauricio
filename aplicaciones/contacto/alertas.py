from concurrent.futures import ThreadPoolExecutor
import json
import logging
import ssl
import threading
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.db import transaction

try:
    import certifi
except ImportError:
    certifi = None

logger = logging.getLogger(__name__)


def _ssl_context():
    if certifi is not None:
        return ssl.create_default_context(cafile=certifi.where())
    return ssl.create_default_context()


def _solo_digitos(valor):
    return "".join(ch for ch in str(valor or "") if ch.isdigit())


def estado_canales_alerta():
    """Devuelve el estado verídico de cada canal de alerta al teléfono y WhatsApp."""
    wa_num = _solo_digitos(getattr(settings, "STUDIO_WHATSAPP_NUMBER", ""))
    wa_cloud = bool(
        getattr(settings, "WHATSAPP_ACCESS_TOKEN", "").strip()
        and getattr(settings, "WHATSAPP_PHONE_NUMBER_ID", "").strip()
        and wa_num
    )
    callmebot = bool(
        getattr(settings, "CALLMEBOT_API_KEY", "").strip()
        and (
            _solo_digitos(getattr(settings, "CALLMEBOT_WHATSAPP_PHONE", ""))
            or wa_num
        )
    )
    telegram = bool(
        getattr(settings, "TELEGRAM_BOT_TOKEN", "").strip()
        and getattr(settings, "TELEGRAM_CHAT_ID", "").strip()
    )
    ntfy = bool(getattr(settings, "NTFY_TOPIC_URL", "").strip())
    webhook = bool(getattr(settings, "ALERT_WEBHOOK_URL", "").strip())
    smtp = bool(
        getattr(settings, "EMAIL_HOST", "").strip()
        and getattr(settings, "CONTACTO_NOTIFICACION_EMAIL", "").strip()
    )
    return {
        "whatsapp_cloud": wa_cloud,
        "whatsapp_callmebot": callmebot,
        "telegram": telegram,
        "ntfy": ntfy,
        "webhook": webhook,
        "smtp": smtp,
        "whatsapp_destino": wa_num,
        "alguno_movil_activo": any((wa_cloud, callmebot, telegram, ntfy, webhook)),
    }


def _enviar_whatsapp_cloud(titulo, cuerpo):
    token = getattr(settings, "WHATSAPP_ACCESS_TOKEN", "").strip()
    phone_id = getattr(settings, "WHATSAPP_PHONE_NUMBER_ID", "").strip()
    destino = _solo_digitos(
        getattr(settings, "WHATSAPP_ALERT_TO", "")
        or getattr(settings, "STUDIO_WHATSAPP_NUMBER", "")
    )
    if not (token and phone_id and destino):
        return False

    plantilla = getattr(settings, "WHATSAPP_TEMPLATE_NAME", "").strip()
    texto = f"*{titulo}*\n{cuerpo}"[:3800]

    if plantilla:
        payload = {
            "messaging_product": "whatsapp",
            "to": destino,
            "type": "template",
            "template": {
                "name": plantilla,
                "language": {"code": getattr(settings, "WHATSAPP_TEMPLATE_LANG", "es") or "es"},
                "components": [
                    {
                        "type": "body",
                        "parameters": [
                            {"type": "text", "text": titulo[:200]},
                            {"type": "text", "text": cuerpo[:900]},
                        ],
                    }
                ],
            },
        }
    else:
        payload = {
            "messaging_product": "whatsapp",
            "to": destino,
            "type": "text",
            "text": {"preview_url": False, "body": texto},
        }

    version = getattr(settings, "WHATSAPP_API_VERSION", "v22.0") or "v22.0"
    req = Request(
        f"https://graph.facebook.com/{version}/{phone_id}/messages",
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urlopen(req, timeout=5, context=_ssl_context()) as resp:
            return 200 <= resp.status < 300
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        logger.warning("Fallo enviando alerta por WhatsApp Cloud API: %s", exc)
        return False


def _enviar_whatsapp_callmebot(titulo, cuerpo):
    api_key = getattr(settings, "CALLMEBOT_API_KEY", "").strip()
    destino = _solo_digitos(
        getattr(settings, "CALLMEBOT_WHATSAPP_PHONE", "")
        or getattr(settings, "STUDIO_WHATSAPP_NUMBER", "")
    )
    if not (api_key and destino):
        return False

    texto = f"{titulo}\n{cuerpo}"[:900]
    url = (
        f"https://api.callmebot.com/whatsapp.php?"
        f"phone=+{destino}&text={quote(texto)}&apikey={quote(api_key)}"
    )
    req = Request(url, method="GET", headers={"User-Agent": "ImpulsoDigital/1.0"})
    try:
        with urlopen(req, timeout=5, context=_ssl_context()) as resp:
            return 200 <= resp.status < 300
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        logger.warning("Fallo enviando alerta por CallMeBot WhatsApp: %s", exc)
        return False


def _enviar_telegram(titulo, cuerpo, enlace=""):
    token = getattr(settings, "TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = getattr(settings, "TELEGRAM_CHAT_ID", "").strip()
    if not (token and chat_id):
        return False

    texto = f"{titulo}\n\n{cuerpo}"
    if enlace:
        texto += f"\n\nAbrir: {enlace}"
    data = urlencode({"chat_id": chat_id, "text": texto[:3900]}).encode("utf-8")
    req = Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=data,
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    try:
        with urlopen(req, timeout=5, context=_ssl_context()) as resp:
            return 200 <= resp.status < 300
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        logger.warning("Fallo enviando alerta push por Telegram: %s", exc)
        return False


def _enviar_ntfy(titulo, cuerpo, enlace=""):
    topic_url = getattr(settings, "NTFY_TOPIC_URL", "").strip()
    if not topic_url:
        return False

    headers = {
        "Title": titulo.encode("ascii", "ignore").decode("ascii")[:120] or "Impulso Digital",
        "Priority": "high",
        "Tags": "bell,incoming_envelope",
        "Content-Type": "text/plain; charset=utf-8",
    }
    if enlace:
        headers["Click"] = enlace
    ntfy_token = getattr(settings, "NTFY_ACCESS_TOKEN", "").strip()
    if ntfy_token:
        headers["Authorization"] = f"Bearer {ntfy_token}"

    req = Request(
        topic_url,
        data=cuerpo[:3000].encode("utf-8"),
        method="POST",
        headers=headers,
    )
    try:
        with urlopen(req, timeout=5, context=_ssl_context()) as resp:
            return 200 <= resp.status < 300
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        logger.warning("Fallo enviando notificación push ntfy: %s", exc)
        return False


def _enviar_webhook(evento, titulo, cuerpo, enlace="", metadatos=None):
    webhook_url = getattr(settings, "ALERT_WEBHOOK_URL", "").strip()
    if not webhook_url:
        return False

    headers = {"Content-Type": "application/json", "User-Agent": "ImpulsoDigital/1.0"}
    secret = getattr(settings, "ALERT_WEBHOOK_TOKEN", "").strip()
    if secret:
        headers["Authorization"] = f"Bearer {secret}"

    payload = {
        "evento": evento,
        "titulo": titulo,
        "mensaje": cuerpo,
        "enlace": enlace,
        "metadatos": metadatos or {},
    }
    req = Request(
        webhook_url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers=headers,
    )
    try:
        with urlopen(req, timeout=5, context=_ssl_context()) as resp:
            return 200 <= resp.status < 300
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        logger.warning("Fallo enviando alerta a webhook externo: %s", exc)
        return False


def enviar_alerta_movil(evento, titulo, cuerpo, *, enlace="", metadatos=None, paralelo=True):
    """Despacha alertas instantáneas a todos los canales móviles/WhatsApp activos."""
    tareas = {
        "whatsapp_cloud": lambda: _enviar_whatsapp_cloud(titulo, cuerpo),
        "whatsapp_callmebot": lambda: _enviar_whatsapp_callmebot(titulo, cuerpo),
        "telegram": lambda: _enviar_telegram(titulo, cuerpo, enlace=enlace),
        "ntfy": lambda: _enviar_ntfy(titulo, cuerpo, enlace=enlace),
        "webhook": lambda: _enviar_webhook(
            evento, titulo, cuerpo, enlace=enlace, metadatos=metadatos
        ),
    }
    if not paralelo:
        return {nombre: fn() for nombre, fn in tareas.items()}

    resultados = {}
    with ThreadPoolExecutor(max_workers=len(tareas)) as executor:
        futuros = {nombre: executor.submit(fn) for nombre, fn in tareas.items()}
        for nombre, futuro in futuros.items():
            try:
                resultados[nombre] = bool(futuro.result())
            except Exception:
                logger.warning("Fallo inesperado en canal de alerta %s", nombre, exc_info=True)
                resultados[nombre] = False
    return resultados


def despachar_alerta_movil_bg(evento, titulo, cuerpo, *, enlace="", metadatos=None):
    """Despacha alertas en segundo plano tras confirmar la transacción (síncrono en tests)."""
    if not getattr(settings, "ALERTAS_ASYNC", False):
        return enviar_alerta_movil(
            evento, titulo, cuerpo, enlace=enlace, metadatos=metadatos, paralelo=True
        )

    def _lanzar():
        hilo = threading.Thread(
            target=enviar_alerta_movil,
            args=(evento, titulo, cuerpo),
            kwargs={"enlace": enlace, "metadatos": metadatos, "paralelo": True},
            daemon=True,
        )
        hilo.start()

    transaction.on_commit(_lanzar)
    return {}

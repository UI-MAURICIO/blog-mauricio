import base64
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import hmac
import json
import logging
import ssl
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

try:
    import certifi
except ImportError:
    certifi = None

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from aplicaciones.contacto.alertas import despachar_alerta_movil_bg
from aplicaciones.contacto.models import MensajeContacto, RespuestaMensaje

from .models import Pago

logger = logging.getLogger(__name__)


def _ssl_context():
    if certifi is not None:
        return ssl.create_default_context(cafile=certifi.where())
    return ssl.create_default_context()


def resumir_estado_pagos_presupuesto(presupuesto):
    """Calcula de forma autoritativa el estado financiero de un presupuesto en servidor."""
    pagos = list(presupuesto.pagos.all())
    total_aprobado = (
        presupuesto.pagos.filter(estado=Pago.Estado.APROBADO).aggregate(
            total=Sum("monto_usd")
        )["total"]
        or Decimal("0.00")
    )
    total_en_revision = (
        presupuesto.pagos.filter(estado=Pago.Estado.EN_REVISION).aggregate(
            total=Sum("monto_usd")
        )["total"]
        or Decimal("0.00")
    )
    total_estimado = presupuesto.total_estimado or Decimal("0.00")
    saldo_pendiente = max(Decimal("0.00"), total_estimado - total_aprobado).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    anticipo = min(presupuesto.anticipo_sugerido or Decimal("0.00"), saldo_pendiente).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )

    if total_estimado > 0 and saldo_pendiente <= Decimal("0.00"):
        estado_clave = "pagado"
        estado_etiqueta = "Pagado 100%"
    elif total_aprobado > 0:
        estado_clave = "anticipo_cubierto"
        estado_etiqueta = "Anticipo cubierto"
    elif total_en_revision > 0:
        estado_clave = "en_revision"
        estado_etiqueta = "Pago en revisión"
    else:
        estado_clave = "pendiente"
        estado_etiqueta = "Pendiente de pago"

    return {
        "pagos": pagos,
        "total_estimado": total_estimado,
        "total_aprobado": total_aprobado,
        "total_en_revision": total_en_revision,
        "saldo_pendiente": saldo_pendiente,
        "anticipo_disponible": anticipo if total_aprobado == 0 else saldo_pendiente,
        "estado_clave": estado_clave,
        "estado_etiqueta": estado_etiqueta,
        "puede_pagar": saldo_pendiente > Decimal("0.00"),
    }


def calcular_monto_modalidad(presupuesto, modalidad):
    """Calcula el monto exacto en USD desde el servidor según la modalidad elegida."""
    resumen = resumir_estado_pagos_presupuesto(presupuesto)
    saldo = resumen["saldo_pendiente"]
    if saldo <= Decimal("0.00"):
        return Decimal("0.00")

    if modalidad == Pago.Modalidad.TOTAL:
        return saldo
    if modalidad == Pago.Modalidad.SALDO:
        return saldo
    # Anticipo sugerido (si ya hay pago previo, cobra el saldo pendiente)
    if resumen["total_aprobado"] > 0:
        return saldo
    anticipo = presupuesto.anticipo_sugerido or saldo
    if anticipo <= Decimal("0.00") or anticipo > saldo:
        return saldo
    return anticipo.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calcular_referencia_ves(monto_usd, config):
    tasa = config.tasa_cambio_ves or Decimal("0.00")
    if tasa <= Decimal("0.00") or monto_usd <= Decimal("0.00"):
        return None
    return (monto_usd * tasa).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def registrar_evento_pago_en_hilo(pago, mensaje_sistema):
    """Publica un aviso automático en el hilo de atención del cliente si existe solicitud."""
    solicitud = getattr(pago.presupuesto, "solicitud", None)
    if not solicitud:
        return
    origen = (
        RespuestaMensaje.Origen.EQUIPO
        if pago.estado in {Pago.Estado.APROBADO, Pago.Estado.RECHAZADO}
        else RespuestaMensaje.Origen.CLIENTE
    )
    RespuestaMensaje.objects.create(
        solicitud=solicitud,
        autor=pago.verificado_por or pago.cliente,
        origen=origen,
        canal_entrega=MensajeContacto.CanalPreferido.PLATAFORMA,
        cuerpo=mensaje_sistema[:4500],
    )
    if pago.estado == Pago.Estado.APROBADO and solicitud.estado == MensajeContacto.Estado.NUEVO:
        solicitud.estado = MensajeContacto.Estado.LEIDO
        solicitud.save(update_fields=["estado", "actualizado"])


def notificar_estado_pago_correo(pago, request=None):
    """Envía correo de confirmación/aviso de pago sin romper el flujo si SMTP no está activo."""
    destinatarios = []
    if pago.presupuesto.solicitud and pago.presupuesto.solicitud.correo:
        destinatarios.append(pago.presupuesto.solicitud.correo)
    elif pago.cliente and pago.cliente.email:
        destinatarios.append(pago.cliente.email)

    notificacion_estudio = getattr(settings, "CONTACTO_NOTIFICACION_EMAIL", "")
    if notificacion_estudio and notificacion_estudio not in destinatarios:
        destinatarios.append(notificacion_estudio)

    recibo_url = pago.get_absolute_url()
    if request is not None:
        recibo_url = request.build_absolute_uri(recibo_url)

    despachar_alerta_movil_bg(
        "pago",
        f"Pago {pago.codigo} ({pago.get_estado_display()}) · ${pago.monto_usd:.2f} USD",
        (
            f"Presupuesto: {pago.presupuesto.folio}\n"
            f"Método: {pago.get_metodo_display()}\n"
            f"Monto: ${pago.monto_usd:.2f} USD\n"
            f"Referencia: {pago.referencia_externa or 'Pendiente'}"
        ),
        enlace=recibo_url,
        metadatos={
            "pago_id": pago.pk,
            "pago_codigo": pago.codigo,
            "presupuesto": pago.presupuesto.folio,
            "metodo": pago.metodo,
            "estado": pago.estado,
            "monto_usd": str(pago.monto_usd),
        },
    )

    if not destinatarios:
        return False

    asunto = f"[Impulso Digital] {pago.codigo} ({pago.presupuesto.folio}) — {pago.get_estado_display()}"
    cuerpo = (
        f"Hola,\n\n"
        f"Se ha actualizado el estado de tu pago en Impulso Digital:\n"
        f"- Código de pago: {pago.codigo}\n"
        f"- Presupuesto: {pago.presupuesto.folio}\n"
        f"- Método: {pago.get_metodo_display()}\n"
        f"- Monto: ${pago.monto_usd:.2f} USD\n"
        f"- Estado: {pago.get_estado_display()}\n"
        f"- Referencia: {pago.referencia_externa or 'Pendiente'}\n\n"
        f"Puedes consultar o imprimir tu recibo aquí:\n{recibo_url}\n"
    )
    try:
        send_mail(
            asunto,
            cuerpo,
            settings.DEFAULT_FROM_EMAIL,
            destinatarios,
            fail_silently=True,
        )
        return True
    except Exception:
        logger.exception("No se pudo enviar correo de notificación para %s", pago.codigo)
        return False


def confirmar_pago_aprobado(pago, *, referencia="", verificado_por=None, nota="", request=None):
    """Marca un pago como aprobado de forma atómica e idempotente y notifica."""
    with transaction.atomic():
        pago_lock = (
            Pago.objects.select_for_update()
            .select_related("presupuesto", "presupuesto__solicitud")
            .get(pk=pago.pk)
        )
        if pago_lock.estado == Pago.Estado.APROBADO:
            return False
        pago_lock.estado = Pago.Estado.APROBADO
        if referencia:
            pago_lock.referencia_externa = referencia[:180]
        if verificado_por is not None:
            pago_lock.verificado_por = verificado_por
        if nota:
            pago_lock.notas_internas = nota[:1500]
        pago_lock.verificado_en = timezone.now()
        pago_lock.save(
            update_fields=[
                "estado",
                "referencia_externa",
                "verificado_por",
                "notas_internas",
                "verificado_en",
                "actualizado",
            ]
        )
        etiqueta_modo = " [SANDBOX]" if pago_lock.es_sandbox else ""
        registrar_evento_pago_en_hilo(
            pago_lock,
            (
                f"Pago aprobado{etiqueta_modo}: {pago_lock.codigo} por ${pago_lock.monto_usd:.2f} USD "
                f"vía {pago_lock.get_metodo_display()} (Presupuesto {pago_lock.presupuesto.folio}, "
                f"ref: {pago_lock.referencia_externa or 'confirmada'})."
            ),
        )
    pago.refresh_from_db()
    notificar_estado_pago_correo(pago_lock, request=request)
    return True


# ---------------------------------------------------------------------------
# Motor Stripe Checkout (REST oficial sin dependencias externas)
# ---------------------------------------------------------------------------
def stripe_credenciales_listas():
    return bool(getattr(settings, "STRIPE_SECRET_KEY", "").strip())


def crear_sesion_stripe(pago, *, success_url, cancel_url):
    """Crea una sesión oficial de Stripe Checkout; devuelve (checkout_url, session_id)."""
    secret_key = getattr(settings, "STRIPE_SECRET_KEY", "").strip()
    if not secret_key:
        return None, None

    centavos = int((pago.monto_usd * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    correo_cliente = ""
    if pago.presupuesto.solicitud and pago.presupuesto.solicitud.correo:
        correo_cliente = pago.presupuesto.solicitud.correo
    elif pago.cliente and pago.cliente.email:
        correo_cliente = pago.cliente.email

    payload = {
        "mode": "payment",
        "success_url": success_url,
        "cancel_url": cancel_url,
        "client_reference_id": str(pago.token),
        "metadata[pago_id]": str(pago.pk),
        "metadata[pago_codigo]": pago.codigo,
        "metadata[presupuesto_folio]": pago.presupuesto.folio,
        "line_items[0][quantity]": "1",
        "line_items[0][price_data][currency]": "usd",
        "line_items[0][price_data][unit_amount]": str(centavos),
        "line_items[0][price_data][product_data][name]": (
            f"Impulso Digital · {pago.presupuesto.folio} ({pago.get_modalidad_display()})"
        ),
        "line_items[0][price_data][product_data][description]": (
            f"Pago {pago.codigo} — {pago.presupuesto.get_modelo_negocio_display()}"
        )[:250],
    }
    if correo_cliente:
        payload["customer_email"] = correo_cliente

    data = urlencode(payload).encode("utf-8")
    req = Request(
        "https://api.stripe.com/v1/checkout/sessions",
        data=data,
        method="POST",
        headers={
            "Authorization": f"Bearer {secret_key}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )
    try:
        with urlopen(req, timeout=15, context=_ssl_context()) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return body.get("url"), body.get("id")
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        logger.warning("Error creando sesión Stripe para %s: %s", pago.codigo, exc)
        return None, None


def verificar_sesion_stripe(session_id, *, expected_client_reference_id=None, expected_amount_usd=None):
    """Consulta Stripe Checkout Session en tiempo real y valida estado, referencia y monto."""
    secret_key = getattr(settings, "STRIPE_SECRET_KEY", "").strip()
    if not secret_key or not session_id:
        return False, "", "unconfigured"

    req = Request(
        f"https://api.stripe.com/v1/checkout/sessions/{quote(session_id, safe='')}",
        method="GET",
        headers={"Authorization": f"Bearer {secret_key}"},
    )
    try:
        with urlopen(req, timeout=15, context=_ssl_context()) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        logger.warning("Error consultando sesión Stripe %s: %s", session_id, exc)
        return False, "", "error"

    payment_status = str(body.get("payment_status") or "")
    if payment_status != "paid":
        return False, "", payment_status

    if expected_client_reference_id is not None:
        client_ref = str(body.get("client_reference_id") or "")
        if client_ref != str(expected_client_reference_id):
            logger.warning(
                "Stripe client_reference_id no coincide para %s (recibido=%s esperado=%s)",
                session_id,
                client_ref,
                expected_client_reference_id,
            )
            return False, "", "mismatch_reference"

    if expected_amount_usd is not None:
        currency = str(body.get("currency") or "").lower()
        centavos_esperados = int(
            (Decimal(expected_amount_usd) * Decimal("100")).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
        )
        try:
            centavos_recibidos = int(body.get("amount_total") or 0)
        except (TypeError, ValueError):
            return False, "", "mismatch_amount"
        if currency != "usd" or centavos_recibidos != centavos_esperados:
            logger.warning(
                "Stripe monto/moneda no coincide para %s (recibido=%s %s esperado=%s usd)",
                session_id,
                centavos_recibidos,
                currency,
                centavos_esperados,
            )
            return False, "", "mismatch_amount"

    referencia = str(body.get("payment_intent") or session_id)
    return True, referencia, "paid"


def verificar_firma_webhook_stripe(payload_bytes, sig_header, webhook_secret, tolerancia_seg=300):
    """Valida firma HMAC-SHA256 oficial de Stripe (Stripe-Signature: t=...,v1=...)."""
    if not sig_header or not webhook_secret:
        return False
    partes = {}
    firmas_v1 = []
    for segmento in sig_header.split(","):
        if "=" not in segmento:
            continue
        k, v = segmento.split("=", 1)
        k = k.strip()
        v = v.strip()
        if k == "v1":
            firmas_v1.append(v)
        else:
            partes[k] = v

    ts_raw = partes.get("t")
    if not ts_raw or not firmas_v1:
        return False
    try:
        ts = int(ts_raw)
    except ValueError:
        return False
    if abs(int(time.time()) - ts) > tolerancia_seg:
        return False

    mensaje = f"{ts}.".encode("utf-8") + payload_bytes
    esperado = hmac.new(
        webhook_secret.encode("utf-8"),
        mensaje,
        hashlib.sha256,
    ).hexdigest()
    return any(hmac.compare_digest(esperado, firma) for firma in firmas_v1)


# ---------------------------------------------------------------------------
# Motor PayPal Orders v2 (REST oficial sin dependencias externas)
# ---------------------------------------------------------------------------
def paypal_credenciales_listas():
    return bool(
        getattr(settings, "PAYPAL_CLIENT_ID", "").strip()
        and getattr(settings, "PAYPAL_CLIENT_SECRET", "").strip()
    )


def _paypal_base_url():
    modo = getattr(settings, "PAYPAL_MODE", "sandbox").strip().lower()
    if modo == "live":
        return "https://api-m.paypal.com"
    return "https://api-m.sandbox.paypal.com"


def _paypal_obtener_token():
    cid = getattr(settings, "PAYPAL_CLIENT_ID", "").strip()
    sec = getattr(settings, "PAYPAL_CLIENT_SECRET", "").strip()
    if not cid or not sec:
        return None
    cred = base64.b64encode(f"{cid}:{sec}".encode("utf-8")).decode("ascii")
    req = Request(
        f"{_paypal_base_url()}/v1/oauth2/token",
        data=b"grant_type=client_credentials",
        method="POST",
        headers={
            "Authorization": f"Basic {cred}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )
    try:
        with urlopen(req, timeout=15, context=_ssl_context()) as resp:
            return json.loads(resp.read().decode("utf-8")).get("access_token")
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        logger.warning("No se pudo autenticar con PayPal API: %s", exc)
        return None


def crear_orden_paypal(pago, *, return_url, cancel_url):
    """Crea una orden PayPal v2; devuelve (approve_url, order_id)."""
    token = _paypal_obtener_token()
    if not token:
        return None, None
    payload = {
        "intent": "CAPTURE",
        "purchase_units": [
            {
                "reference_id": pago.codigo,
                "custom_id": str(pago.token),
                "description": f"Impulso Digital · {pago.presupuesto.folio} ({pago.get_modalidad_display()})"[:120],
                "amount": {
                    "currency_code": "USD",
                    "value": f"{pago.monto_usd:.2f}",
                },
            }
        ],
        "application_context": {
            "brand_name": "Impulso Digital",
            "user_action": "PAY_NOW",
            "return_url": return_url,
            "cancel_url": cancel_url,
        },
    }
    req = Request(
        f"{_paypal_base_url()}/v2/checkout/orders",
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urlopen(req, timeout=15, context=_ssl_context()) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        order_id = body.get("id")
        approve_url = next(
            (lnk.get("href") for lnk in body.get("links", []) if lnk.get("rel") == "approve"),
            None,
        )
        return approve_url, order_id
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        logger.warning("Error creando orden PayPal para %s: %s", pago.codigo, exc)
        return None, None


def capturar_orden_paypal(order_id, *, expected_custom_id=None, expected_amount_usd=None):
    """Captura una orden PayPal aprobada por el cliente y valida pertenencia y monto."""
    token = _paypal_obtener_token()
    if not token or not order_id:
        return False, ""
    req = Request(
        f"{_paypal_base_url()}/v2/checkout/orders/{order_id}/capture",
        data=b"{}",
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urlopen(req, timeout=15, context=_ssl_context()) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        estado = body.get("status", "")
        if estado != "COMPLETED":
            return False, ""
        capture_id = order_id
        unidad = {}
        captura = {}
        try:
            unidad = body["purchase_units"][0]
            captura = unidad["payments"]["captures"][0]
            capture_id = captura.get("id") or order_id
        except (KeyError, IndexError, TypeError):
            unidad = {}
            captura = {}
        if expected_custom_id is not None:
            custom_id = str(captura.get("custom_id") or unidad.get("custom_id") or "")
            if custom_id != str(expected_custom_id):
                logger.warning(
                    "PayPal custom_id no coincide para orden %s (recibido=%s esperado=%s)",
                    order_id,
                    custom_id,
                    expected_custom_id,
                )
                return False, ""
        if expected_amount_usd is not None:
            amount_info = captura.get("amount") or {}
            currency = str(amount_info.get("currency_code") or "").upper()
            try:
                value = Decimal(str(amount_info.get("value") or "0"))
            except Exception:
                return False, ""
            if currency != "USD" or value.quantize(Decimal("0.01")) != Decimal(expected_amount_usd).quantize(Decimal("0.01")):
                logger.warning(
                    "PayPal monto/moneda no coincide para orden %s (recibido=%s %s esperado=%s USD)",
                    order_id,
                    value,
                    currency,
                    expected_amount_usd,
                )
                return False, ""
        return True, capture_id
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        logger.warning("Error capturando orden PayPal %s: %s", order_id, exc)
        return False, ""

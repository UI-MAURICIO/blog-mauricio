from decimal import Decimal
import json
import os
import uuid

from django.conf import settings
from django.contrib import messages
from django.http import (
    FileResponse,
    Http404,
    HttpResponse,
    HttpResponseBadRequest,
    HttpResponseForbidden,
)
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from aplicaciones.contacto.models import Presupuesto

from .forms import CheckoutHibridoForm
from .models import ConfiguracionPago, Pago
from .pasarelas import (
    calcular_monto_modalidad,
    calcular_referencia_ves,
    capturar_orden_paypal,
    confirmar_pago_aprobado,
    crear_orden_paypal,
    crear_sesion_stripe,
    notificar_estado_pago_correo,
    paypal_credenciales_listas,
    registrar_evento_pago_en_hilo,
    resumir_estado_pagos_presupuesto,
    stripe_credenciales_listas,
    verificar_firma_webhook_stripe,
    verificar_sesion_stripe,
)


def _puede_usar_sandbox(config):
    return bool(config.modo_sandbox or settings.DEBUG)


def checkout_presupuesto(request, pk, token):
    presupuesto = get_object_or_404(
        Presupuesto.objects.select_related("solicitud", "cliente").prefetch_related(
            "items", "pagos"
        ),
        pk=pk,
        token=token,
    )
    config = ConfiguracionPago.obtener()
    resumen = resumir_estado_pagos_presupuesto(presupuesto)
    metodos_activos = config.metodos_activos()

    if not resumen["puede_pagar"]:
        messages.info(
            request,
            f"El presupuesto {presupuesto.folio} ya se encuentra pagado al 100%.",
        )
        return redirect(presupuesto.get_absolute_url())

    tiene_anticipo_cubierto = resumen["total_aprobado"] > Decimal("0.00")
    monto_anticipo = calcular_monto_modalidad(presupuesto, Pago.Modalidad.ANTICIPO)
    monto_total = calcular_monto_modalidad(presupuesto, Pago.Modalidad.TOTAL)

    if request.method == "POST":
        form = CheckoutHibridoForm(
            request.POST,
            request.FILES,
            metodos_permitidos=metodos_activos,
            tiene_anticipo_cubierto=tiene_anticipo_cubierto,
        )
        if form.is_valid():
            modalidad = form.cleaned_data["modalidad"]
            metodo = form.cleaned_data["metodo"]
            monto_usd = calcular_monto_modalidad(presupuesto, modalidad)
            if monto_usd <= Decimal("0.00"):
                messages.info(request, "No hay saldo pendiente por pagar en este presupuesto.")
                return redirect(presupuesto.get_absolute_url())

            ref_local = (
                calcular_referencia_ves(monto_usd, config)
                if metodo
                in {Pago.Metodo.PAGO_MOVIL, Pago.Metodo.TRANSFERENCIA, Pago.Metodo.UBII}
                else None
            )
            cliente = presupuesto.cliente or (
                request.user if request.user.is_authenticated else None
            )

            # 1) Pagos manuales directos (Zelle, Binance, Pago Móvil, Transferencia)
            if metodo in Pago.METODOS_MANUALES:
                pago = Pago.objects.create(
                    presupuesto=presupuesto,
                    cliente=cliente,
                    modalidad=modalidad,
                    metodo=metodo,
                    estado=Pago.Estado.EN_REVISION,
                    monto_usd=monto_usd,
                    monto_referencia_local=ref_local,
                    referencia_externa=form.cleaned_data["referencia_externa"].strip(),
                    titular_origen=form.cleaned_data["titular_origen"].strip(),
                    comprobante=form.cleaned_data.get("comprobante"),
                    notas_cliente=form.cleaned_data.get("notas_cliente", "").strip(),
                    es_sandbox=False,
                )
                registrar_evento_pago_en_hilo(
                    pago,
                    (
                        f"Comprobante de pago reportado ({pago.codigo}): "
                        f"${pago.monto_usd:.2f} USD vía {pago.get_metodo_display()} · "
                        f"Ref: {pago.referencia_externa} · Emisor: {pago.titular_origen}."
                    ),
                )
                notificar_estado_pago_correo(pago, request=request)
                messages.success(
                    request,
                    f"¡Pago {pago.codigo} reportado! Nuestro equipo verificará tu comprobante en breve.",
                )
                return redirect(pago.get_absolute_url())

            # 2) Stripe Checkout automático
            if metodo == Pago.Metodo.STRIPE:
                pago = Pago.objects.create(
                    presupuesto=presupuesto,
                    cliente=cliente,
                    modalidad=modalidad,
                    metodo=Pago.Metodo.STRIPE,
                    estado=Pago.Estado.PENDIENTE,
                    monto_usd=monto_usd,
                    notas_cliente=form.cleaned_data.get("notas_cliente", "").strip(),
                    es_sandbox=not stripe_credenciales_listas(),
                )
                if stripe_credenciales_listas():
                    success_url = request.build_absolute_uri(
                        reverse("pagos:stripe_retorno", kwargs={"pk": pago.pk, "token": pago.token})
                    ) + "?session_id={CHECKOUT_SESSION_ID}"
                    cancel_url = request.build_absolute_uri(
                        reverse("pagos:stripe_cancelado", kwargs={"pk": pago.pk, "token": pago.token})
                    )
                    checkout_url, session_id = crear_sesion_stripe(
                        pago,
                        success_url=success_url,
                        cancel_url=cancel_url,
                    )
                    if checkout_url and session_id:
                        pago.referencia_externa = session_id
                        pago.save(update_fields=["referencia_externa", "actualizado"])
                        return redirect(checkout_url)
                    pago.estado = Pago.Estado.CANCELADO
                    pago.notas_internas = "No se pudo iniciar sesión remota con Stripe."
                    pago.save(update_fields=["estado", "notas_internas", "actualizado"])
                    messages.error(
                        request,
                        "No se pudo conectar con Stripe en este momento. Puedes intentar de nuevo o elegir otro método.",
                    )
                    return redirect(
                        "pagos:checkout", pk=presupuesto.pk, token=presupuesto.token
                    )

                if _puede_usar_sandbox(config):
                    pago.referencia_externa = f"cs_test_{uuid.uuid4().hex[:18]}"
                    pago.es_sandbox = True
                    pago.save(update_fields=["referencia_externa", "es_sandbox", "actualizado"])
                    return redirect("pagos:sandbox", pk=pago.pk, token=pago.token)

                pago.estado = Pago.Estado.CANCELADO
                pago.save(update_fields=["estado", "actualizado"])
                messages.error(
                    request,
                    "Stripe aún no está configurado en el servidor. Elige PayPal o un método directo.",
                )
                return redirect("pagos:checkout", pk=presupuesto.pk, token=presupuesto.token)

            # 3) PayPal Checkout automático
            if metodo == Pago.Metodo.PAYPAL:
                pago = Pago.objects.create(
                    presupuesto=presupuesto,
                    cliente=cliente,
                    modalidad=modalidad,
                    metodo=Pago.Metodo.PAYPAL,
                    estado=Pago.Estado.PENDIENTE,
                    monto_usd=monto_usd,
                    notas_cliente=form.cleaned_data.get("notas_cliente", "").strip(),
                    es_sandbox=not paypal_credenciales_listas(),
                )
                if paypal_credenciales_listas():
                    return_url = request.build_absolute_uri(
                        reverse("pagos:paypal_retorno", kwargs={"pk": pago.pk, "token": pago.token})
                    )
                    cancel_url = request.build_absolute_uri(
                        reverse("pagos:paypal_cancelado", kwargs={"pk": pago.pk, "token": pago.token})
                    )
                    approve_url, order_id = crear_orden_paypal(
                        pago,
                        return_url=return_url,
                        cancel_url=cancel_url,
                    )
                    if approve_url and order_id:
                        pago.referencia_externa = order_id
                        pago.save(update_fields=["referencia_externa", "actualizado"])
                        return redirect(approve_url)
                    pago.estado = Pago.Estado.CANCELADO
                    pago.notas_internas = "No se pudo crear la orden remota en PayPal."
                    pago.save(update_fields=["estado", "notas_internas", "actualizado"])
                    messages.error(
                        request,
                        "No se pudo conectar con PayPal en este momento. Intenta de nuevo o selecciona otro método.",
                    )
                    return redirect(
                        "pagos:checkout", pk=presupuesto.pk, token=presupuesto.token
                    )

                if _puede_usar_sandbox(config):
                    pago.referencia_externa = f"PAYPAL-TEST-{uuid.uuid4().hex[:12].upper()}"
                    pago.es_sandbox = True
                    pago.save(update_fields=["referencia_externa", "es_sandbox", "actualizado"])
                    return redirect("pagos:sandbox", pk=pago.pk, token=pago.token)

                pago.estado = Pago.Estado.CANCELADO
                pago.save(update_fields=["estado", "actualizado"])
                messages.error(
                    request,
                    "PayPal aún no tiene credenciales de producción configuradas. Selecciona otro método.",
                )
                return redirect("pagos:checkout", pk=presupuesto.pk, token=presupuesto.token)
    else:
        inicial = {
            "modalidad": (
                Pago.Modalidad.SALDO if tiene_anticipo_cubierto else Pago.Modalidad.ANTICIPO
            ),
            "metodo": metodos_activos[0] if metodos_activos else Pago.Metodo.ZELLE,
        }
        form = CheckoutHibridoForm(
            initial=inicial,
            metodos_permitidos=metodos_activos,
            tiene_anticipo_cubierto=tiene_anticipo_cubierto,
        )

    return render(
        request,
        "pagos/checkout.html",
        {
            "presupuesto": presupuesto,
            "config": config,
            "resumen": resumen,
            "form": form,
            "metodos_activos": metodos_activos,
            "tiene_anticipo_cubierto": tiene_anticipo_cubierto,
            "monto_anticipo": monto_anticipo,
            "monto_total": monto_total,
            "ves_anticipo": calcular_referencia_ves(monto_anticipo, config),
            "ves_total": calcular_referencia_ves(monto_total, config),
            "stripe_live": stripe_credenciales_listas(),
            "paypal_live": paypal_credenciales_listas(),
        },
    )


def sandbox_checkout(request, pk, token):
    """Simulador oficial de entorno sandbox para probar Stripe/PayPal antes de claves Live."""
    pago = get_object_or_404(
        Pago.objects.select_related("presupuesto", "presupuesto__solicitud"),
        pk=pk,
        token=token,
    )
    config = ConfiguracionPago.obtener()
    if not (pago.es_sandbox and _puede_usar_sandbox(config)):
        return HttpResponseForbidden("El modo sandbox no está habilitado para este pago.")

    if pago.estado == Pago.Estado.APROBADO:
        return redirect(pago.get_absolute_url())

    if request.method == "POST":
        decision = request.POST.get("decision", "").strip()
        if decision == "aprobar":
            confirmar_pago_aprobado(
                pago,
                referencia=pago.referencia_externa or f"SBX-{pago.pk:04d}",
                nota="Pago aprobado automáticamente en modo sandbox.",
                request=request,
            )
            messages.success(
                request,
                f"Pago {pago.codigo} confirmado en modo pruebas (Sandbox).",
            )
            return redirect(pago.get_absolute_url())
        pago.estado = Pago.Estado.CANCELADO
        pago.notas_internas = "Cancelado por el cliente en pantalla sandbox."
        pago.save(update_fields=["estado", "notas_internas", "actualizado"])
        messages.info(request, "El pago en modo pruebas fue cancelado.")
        return redirect(
            "pagos:checkout",
            pk=pago.presupuesto.pk,
            token=pago.presupuesto.token,
        )

    return render(request, "pagos/sandbox.html", {"pago": pago})


def stripe_retorno(request, pk, token):
    pago = get_object_or_404(Pago.objects.select_related("presupuesto"), pk=pk, token=token)
    query_session_id = request.GET.get("session_id", "").strip()
    if pago.referencia_externa and query_session_id and query_session_id != pago.referencia_externa:
        messages.warning(
            request,
            "La referencia recibida de Stripe no coincide con este pago. Operación bloqueada por seguridad.",
        )
        return redirect(pago.get_absolute_url())
    if pago.estado == Pago.Estado.APROBADO:
        return redirect(pago.get_absolute_url())

    session_id = pago.referencia_externa or query_session_id
    if session_id and not pago.referencia_externa:
        pago.referencia_externa = session_id[:180]
        pago.save(update_fields=["referencia_externa", "actualizado"])

    if stripe_credenciales_listas() and session_id:
        pagado, ref_stripe, status_stripe = verificar_sesion_stripe(
            session_id,
            expected_client_reference_id=str(pago.token),
            expected_amount_usd=pago.monto_usd,
        )
        if pagado:
            confirmar_pago_aprobado(
                pago,
                referencia=ref_stripe or session_id,
                nota="Confirmado automáticamente al consultar sesión Stripe Checkout.",
                request=request,
            )
            messages.success(request, f"¡Pago {pago.codigo} confirmado correctamente vía Stripe!")
            return redirect(pago.get_absolute_url())
        if status_stripe in {"mismatch_reference", "mismatch_amount"}:
            messages.warning(
                request,
                "La sesión de Stripe no coincide con el monto o folio de este pago. Operación bloqueada por seguridad.",
            )
            return redirect(pago.get_absolute_url())
        messages.info(
            request,
            f"El pago {pago.codigo} aún figura pendiente de confirmación en Stripe. En cuanto se liquide quedará aprobado automáticamente.",
        )
        return redirect(pago.get_absolute_url())

    messages.info(
        request,
        f"Recibimos tu retorno de Stripe ({pago.codigo}). En cuanto llegue la confirmación del webhook quedará aprobado.",
    )
    return redirect(pago.get_absolute_url())


def stripe_cancelado(request, pk, token):
    pago = get_object_or_404(Pago.objects.select_related("presupuesto"), pk=pk, token=token)
    if pago.estado == Pago.Estado.PENDIENTE:
        pago.estado = Pago.Estado.CANCELADO
        pago.save(update_fields=["estado", "actualizado"])
    messages.info(request, "Cancelaste el pago con Stripe. Puedes elegir otro método cuando gustes.")
    return redirect("pagos:checkout", pk=pago.presupuesto.pk, token=pago.presupuesto.token)


def paypal_retorno(request, pk, token):
    pago = get_object_or_404(Pago.objects.select_related("presupuesto"), pk=pk, token=token)
    query_order_id = request.GET.get("token", "").strip()
    if pago.referencia_externa and query_order_id and query_order_id != pago.referencia_externa:
        messages.warning(
            request,
            "La referencia recibida de PayPal no coincide con este pago. Operación bloqueada por seguridad.",
        )
        return redirect(pago.get_absolute_url())
    order_id = pago.referencia_externa or query_order_id
    if not order_id:
        messages.warning(request, "No se encontró una orden de PayPal asociada a este pago.")
        return redirect(pago.get_absolute_url())
    if pago.estado == Pago.Estado.APROBADO:
        return redirect(pago.get_absolute_url())
    ok, capture_id = capturar_orden_paypal(
        order_id,
        expected_custom_id=str(pago.token),
        expected_amount_usd=pago.monto_usd,
    )
    if ok:
        confirmar_pago_aprobado(
            pago,
            referencia=capture_id or order_id,
            nota="Capturado automáticamente mediante API PayPal Orders v2.",
            request=request,
        )
        messages.success(request, f"¡Pago {pago.codigo} confirmado correctamente vía PayPal!")
        return redirect(pago.get_absolute_url())
    messages.warning(
        request,
        "No pudimos capturar automáticamente la orden de PayPal. Nuestro equipo revisará la operación.",
    )
    return redirect(pago.get_absolute_url())


def paypal_cancelado(request, pk, token):
    pago = get_object_or_404(Pago.objects.select_related("presupuesto"), pk=pk, token=token)
    if pago.estado == Pago.Estado.PENDIENTE:
        pago.estado = Pago.Estado.CANCELADO
        pago.save(update_fields=["estado", "actualizado"])
    messages.info(request, "Cancelaste el pago con PayPal. Puedes intentar con otro método.")
    return redirect("pagos:checkout", pk=pago.presupuesto.pk, token=pago.presupuesto.token)


@csrf_exempt
@require_POST
def stripe_webhook(request):
    """Webhook oficial de Stripe con validación criptográfica HMAC-SHA256."""
    webhook_secret = getattr(settings, "STRIPE_WEBHOOK_SECRET", "").strip()
    sig_header = request.META.get("HTTP_STRIPE_SIGNATURE", "")
    payload_bytes = request.body or b""

    if not webhook_secret or not verificar_firma_webhook_stripe(
        payload_bytes, sig_header, webhook_secret
    ):
        return HttpResponseForbidden("Firma de webhook Stripe inválida o no configurada.")

    try:
        evento = json.loads(payload_bytes.decode("utf-8"))
    except ValueError:
        return HttpResponseBadRequest("Payload JSON inválido.")

    tipo = evento.get("type", "")
    objeto = (evento.get("data") or {}).get("object") or {}

    if tipo in {"checkout.session.completed", "checkout.session.async_payment_succeeded"}:
        session_id = objeto.get("id", "")
        token_ref = objeto.get("client_reference_id", "")
        payment_intent = objeto.get("payment_intent", "") or session_id
        pago = None
        if token_ref:
            try:
                pago = Pago.objects.select_related("presupuesto", "presupuesto__solicitud").filter(
                    token=uuid.UUID(str(token_ref))
                ).first()
            except ValueError:
                pago = None
        if pago is None and session_id:
            pago = Pago.objects.select_related("presupuesto", "presupuesto__solicitud").filter(
                referencia_externa=session_id
            ).first()
        if pago is not None:
            confirmar_pago_aprobado(
                pago,
                referencia=payment_intent or session_id,
                nota=f"Confirmado automáticamente por webhook Stripe ({tipo}).",
                request=request,
            )

    return HttpResponse("ok", status=200)


def recibo_pago(request, pk, token):
    pago = get_object_or_404(
        Pago.objects.select_related(
            "presupuesto", "presupuesto__solicitud", "cliente", "verificado_por"
        ),
        pk=pk,
        token=token,
    )
    resumen = resumir_estado_pagos_presupuesto(pago.presupuesto)
    es_equipo = request.user.is_authenticated and (
        request.user.is_superuser or request.user.is_staff
    )
    es_dueno = (
        request.user.is_authenticated
        and pago.presupuesto.cliente_id == request.user.id
        and pago.presupuesto.solicitud_id
    )
    return render(
        request,
        "pagos/recibo.html",
        {
            "pago": pago,
            "presupuesto": pago.presupuesto,
            "resumen": resumen,
            "es_equipo": es_equipo,
            "es_dueno": es_dueno,
        },
    )


def comprobante_pago(request, pk, token):
    """Sirve comprobantes bancarios de forma privada (requiere token UUID válido o permiso de pagos)."""
    pago = get_object_or_404(Pago, pk=pk, token=token)
    if not pago.comprobante:
        raise Http404("Este pago no tiene comprobante adjunto.")
    try:
        archivo = pago.comprobante.open("rb")
    except OSError as exc:
        raise Http404("El archivo de comprobante no está disponible.") from exc
    nombre = os.path.basename(pago.comprobante.name or f"comprobante-{pago.codigo}")
    respuesta = FileResponse(archivo, as_attachment=True, filename=nombre)
    respuesta["Cache-Control"] = "private, no-store, no-cache, must-revalidate"
    respuesta["X-Content-Type-Options"] = "nosniff"
    respuesta["X-Robots-Tag"] = "noindex, nofollow"
    return respuesta

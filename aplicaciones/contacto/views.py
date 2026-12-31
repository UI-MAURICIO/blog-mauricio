import json

from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from aplicaciones.catalogo.agente_faq import PREGUNTAS_FRECUENTES
from aplicaciones.catalogo.models import Producto
from aplicaciones.pagos.pasarelas import resumir_estado_pagos_presupuesto
from aplicaciones.servicios.models import Servicio

from .canales import (
    construir_url_whatsapp,
    notificar_acuse_cliente,
    notificar_nueva_solicitud,
)
from .forms import ContactoForm
from .models import ItemPresupuesto, Presupuesto
from .presupuesto import (
    calcular_totales_presupuesto,
    construir_resumen_texto_presupuesto,
    resolver_items_desde_seleccion,
)


def _catalogo_cotizable_json(productos, servicios):
    return {
        "productos": [
            {
                "id": f"producto:{p.slug}",
                "slug": p.slug,
                "type": "producto",
                "name": p.nombre,
                "category": p.categoria.nombre if p.categoria else "Catálogo",
                "billing": p.get_modelo_cobro_display(),
                "price": float(p.precio_usd),
                "labor": float(p.mano_obra_usd),
                "url": p.get_absolute_url(),
            }
            for p in productos
        ],
        "servicios": [
            {
                "id": f"servicio:{s.slug}",
                "slug": s.slug,
                "type": "servicio",
                "name": s.titulo,
                "category": s.get_modalidad_display(),
                "billing": s.get_modelo_cobro_display(),
                "price": float(s.precio_usd),
                "labor": float(s.mano_obra_usd),
                "url": s.get_absolute_url(),
            }
            for s in servicios
        ],
    }


def _tiene_datos_presupuesto(form, items):
    if items:
        return True
    if form.cleaned_data.get("modo_presupuesto") == "1":
        return True
    return any(
        bool(form.cleaned_data.get(campo))
        for campo in (
            "empresa_negocio",
            "sector_industria",
            "objetivo_principal",
            "contenido_requerido",
            "referencias_visuales",
        )
    )


def contacto(request):
    productos = list(
        Producto.objects.filter(activo=True)
        .select_related("categoria")
        .order_by("orden", "nombre")
    )
    servicios = list(Servicio.objects.publicados().order_by("titulo"))

    if request.method == "POST":
        form = ContactoForm(request.POST)
        if form.is_valid():
            seleccion_raw = []
            raw_json = (form.cleaned_data.get("seleccion_json") or "").strip()
            if raw_json:
                try:
                    parsed = json.loads(raw_json)
                    if isinstance(parsed, list):
                        seleccion_raw = parsed
                except json.JSONDecodeError:
                    seleccion_raw = []

            if not seleccion_raw and form.cleaned_data.get("producto"):
                producto_sel = form.cleaned_data["producto"]
                seleccion_raw = [
                    {"type": "producto", "slug": producto_sel.slug, "quantity": 1}
                ]

            items = resolver_items_desde_seleccion(seleccion_raw)
            generar_presupuesto = _tiene_datos_presupuesto(form, items)

            with transaction.atomic():
                solicitud = form.save(commit=False)
                if request.user.is_authenticated:
                    solicitud.cliente = request.user
                if not solicitud.producto_id:
                    primer_producto = next(
                        (item["producto"] for item in items if item["producto"] is not None),
                        None,
                    )
                    if primer_producto:
                        solicitud.producto = primer_producto
                solicitud.save()

                presupuesto = None
                if generar_presupuesto:
                    modelo_negocio = (
                        form.cleaned_data.get("modelo_negocio")
                        or Presupuesto.ModeloNegocio.LLAVE_EN_MANO
                    )
                    estado_material = (
                        form.cleaned_data.get("estado_material")
                        or Presupuesto.EstadoMaterial.PARCIAL
                    )
                    complejidad = (
                        form.cleaned_data.get("complejidad")
                        or Presupuesto.Complejidad.ESTANDAR
                    )
                    urgencia = (
                        form.cleaned_data.get("urgencia")
                        or Presupuesto.Urgencia.NORMAL
                    )
                    contenido = list(
                        dict.fromkeys(form.cleaned_data.get("contenido_requerido") or [])
                    )

                    totales = calcular_totales_presupuesto(
                        items,
                        modelo_negocio=modelo_negocio,
                        estado_material=estado_material,
                        complejidad=complejidad,
                        urgencia=urgencia,
                        contenido_requerido=contenido,
                    )
                    presupuesto = Presupuesto.objects.create(
                        solicitud=solicitud,
                        cliente=request.user if request.user.is_authenticated else None,
                        modelo_negocio=modelo_negocio,
                        empresa_negocio=form.cleaned_data.get("empresa_negocio", "").strip(),
                        sector_industria=form.cleaned_data.get("sector_industria", "").strip(),
                        objetivo_principal=form.cleaned_data.get("objetivo_principal", "").strip(),
                        contenido_requerido=contenido,
                        estado_material=estado_material,
                        complejidad=complejidad,
                        urgencia=urgencia,
                        referencias_visuales=form.cleaned_data.get("referencias_visuales", "").strip(),
                        notas_alcance=solicitud.mensaje[:3000],
                        **totales,
                    )
                    ItemPresupuesto.objects.bulk_create(
                        [
                            ItemPresupuesto(
                                presupuesto=presupuesto,
                                tipo=item["tipo"],
                                producto=item["producto"],
                                servicio=item["servicio"],
                                nombre=item["nombre"],
                                cantidad=item["cantidad"],
                                precio_unitario=item["precio_unitario"],
                                mano_obra_unitaria=item["mano_obra_unitaria"],
                                subtotal=item["subtotal"],
                            )
                            for item in items
                        ]
                    )

                    resumen = construir_resumen_texto_presupuesto(presupuesto)
                    solicitud.mensaje = f"{solicitud.mensaje.strip()}\n\n---\n{resumen}"[:5000]
                    solicitud.save(update_fields=["mensaje"])

            notificar_nueva_solicitud(solicitud)
            notificar_acuse_cliente(solicitud)
            if presupuesto:
                messages.success(
                    request,
                    f"¡Presupuesto {presupuesto.folio} generado! Tu solicitud fue enviada al equipo.",
                )
                return redirect(presupuesto.get_absolute_url())

            messages.success(
                request,
                "Gracias. Tu mensaje fue recibido.",
                extra_tags="clear-cart",
            )
            return redirect("contacto:formulario")
    else:
        inicial = {}
        if request.user.is_authenticated:
            inicial["nombre"] = request.user.get_full_name().strip() or request.user.username
            if request.user.email:
                inicial["correo"] = request.user.email
            perfil = getattr(request.user, "perfil", None)
            if perfil:
                inicial["telefono_whatsapp"] = perfil.telefono_whatsapp
                inicial["red_social"] = perfil.red_social
                inicial["canal_preferido"] = perfil.canal_preferido
        producto_slug = request.GET.get("producto", "").strip()[:120]
        if producto_slug:
            producto = Producto.objects.filter(slug=producto_slug, activo=True).first()
            if producto:
                inicial["producto"] = producto.pk
                inicial.setdefault("asunto", f"Presupuesto sobre {producto.nombre}")
        asunto_qs = request.GET.get("asunto", "").strip()[:140]
        if asunto_qs and "asunto" not in inicial:
            inicial["asunto"] = asunto_qs
        form = ContactoForm(initial=inicial)

    return render(
        request,
        "contacto/formulario.html",
        {
            "form": form,
            "productos_cotizables": productos,
            "servicios_cotizables": servicios,
            "catalogo_cotizable_json": _catalogo_cotizable_json(productos, servicios),
            "preguntas_frecuentes": PREGUNTAS_FRECUENTES,
        },
    )


def presupuesto_detalle(request, pk, token):
    presupuesto = get_object_or_404(
        Presupuesto.objects.select_related("solicitud", "cliente").prefetch_related(
            "items__producto", "items__servicio", "pagos"
        ),
        pk=pk,
        token=token,
    )
    resumen_pagos = resumir_estado_pagos_presupuesto(presupuesto)
    resumen = construir_resumen_texto_presupuesto(presupuesto)
    whatsapp_presupuesto_url = construir_url_whatsapp(
        getattr(settings, "STUDIO_WHATSAPP_NUMBER", ""),
        resumen,
    )
    es_dueno = (
        request.user.is_authenticated
        and presupuesto.cliente_id == request.user.id
        and presupuesto.solicitud_id
    )
    es_equipo = request.user.is_authenticated and (
        request.user.is_superuser or request.user.is_staff
    )
    return render(
        request,
        "contacto/presupuesto_detalle.html",
        {
            "presupuesto": presupuesto,
            "resumen_pagos": resumen_pagos,
            "whatsapp_presupuesto_url": whatsapp_presupuesto_url,
            "es_dueno": es_dueno,
            "es_equipo": es_equipo,
        },
    )

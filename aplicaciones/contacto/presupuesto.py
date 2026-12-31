"""Motor de cálculo de presupuestos en USD (productos + servicios + mano de obra)."""

from decimal import Decimal, ROUND_HALF_UP

from aplicaciones.catalogo.models import Producto
from aplicaciones.servicios.models import Servicio

from .models import ItemPresupuesto, Presupuesto

DOS_DECIMALES = Decimal("0.01")

COSTO_MATERIAL = {
    Presupuesto.EstadoMaterial.COMPLETO: Decimal("0.00"),
    Presupuesto.EstadoMaterial.PARCIAL: Decimal("90.00"),
    Presupuesto.EstadoMaterial.DESDE_CERO: Decimal("180.00"),
}

COSTO_POR_BLOQUE_CONTENIDO = {
    Presupuesto.EstadoMaterial.COMPLETO: Decimal("25.00"),
    Presupuesto.EstadoMaterial.PARCIAL: Decimal("45.00"),
    Presupuesto.EstadoMaterial.DESDE_CERO: Decimal("65.00"),
}

FACTOR_COMPLEJIDAD = {
    Presupuesto.Complejidad.ESTANDAR: Decimal("1.00"),
    Presupuesto.Complejidad.INTERMEDIA: Decimal("1.20"),
    Presupuesto.Complejidad.AVANZADA: Decimal("1.45"),
}

FACTOR_MODELO_MANO_OBRA = {
    Presupuesto.ModeloNegocio.LLAVE_EN_MANO: Decimal("1.00"),
    Presupuesto.ModeloNegocio.POR_FASES: Decimal("1.05"),
    Presupuesto.ModeloNegocio.RETAINER: Decimal("0.92"),
    Presupuesto.ModeloNegocio.MVP: Decimal("0.90"),
}

PORCENTAJE_ANTICIPO = {
    Presupuesto.ModeloNegocio.LLAVE_EN_MANO: Decimal("0.50"),
    Presupuesto.ModeloNegocio.POR_FASES: Decimal("0.35"),
    Presupuesto.ModeloNegocio.RETAINER: Decimal("1.00"),
    Presupuesto.ModeloNegocio.MVP: Decimal("0.50"),
}

RECARGO_URGENCIA_PCT = {
    Presupuesto.Urgencia.NORMAL: Decimal("0.00"),
    Presupuesto.Urgencia.PRIORITARIA: Decimal("0.15"),
    Presupuesto.Urgencia.EXPRESS: Decimal("0.30"),
}

MANO_OBRA_MINIMA_A_MEDIDA = Decimal("150.00")


def redondear_usd(valor):
    return Decimal(valor).quantize(DOS_DECIMALES, rounding=ROUND_HALF_UP)


def formatear_usd(valor):
    monto = redondear_usd(valor)
    return f"${monto:,.2f} USD"


def resolver_items_desde_seleccion(seleccion_raw):
    """
    Valida y resuelve ítems enviados desde el carrito/formulario contra la base de datos.
    Nunca confía en precios enviados por el cliente.
    """
    if not isinstance(seleccion_raw, list):
        return []

    productos_por_slug = {
        p.slug: p for p in Producto.objects.filter(activo=True)
    }
    servicios_por_slug = {
        s.slug: s for s in Servicio.objects.publicados()
    }

    agrupados = {}
    for entrada in seleccion_raw[:40]:
        if not isinstance(entrada, dict):
            continue
        tipo = str(entrada.get("type") or entrada.get("tipo") or "producto").strip().lower()
        slug = str(entrada.get("slug") or entrada.get("id") or "").strip()[:200]
        if slug.startswith("servicio:"):
            tipo = "servicio"
            slug = slug.split(":", 1)[1]
        elif slug.startswith("producto:"):
            tipo = "producto"
            slug = slug.split(":", 1)[1]

        try:
            cantidad = int(entrada.get("quantity") or entrada.get("cantidad") or 1)
        except (TypeError, ValueError):
            cantidad = 1
        cantidad = max(1, min(20, cantidad))

        if tipo == "servicio":
            objeto = servicios_por_slug.get(slug)
            if not objeto:
                continue
            clave = ("servicio", objeto.slug)
            if clave in agrupados:
                agrupados[clave]["cantidad"] = min(20, agrupados[clave]["cantidad"] + cantidad)
            else:
                agrupados[clave] = {
                    "tipo": ItemPresupuesto.TipoItem.SERVICIO,
                    "producto": None,
                    "servicio": objeto,
                    "nombre": objeto.titulo,
                    "cantidad": cantidad,
                    "precio_unitario": redondear_usd(objeto.precio_usd),
                    "mano_obra_unitaria": redondear_usd(objeto.mano_obra_usd),
                }
        else:
            objeto = productos_por_slug.get(slug)
            if not objeto:
                continue
            clave = ("producto", objeto.slug)
            if clave in agrupados:
                agrupados[clave]["cantidad"] = min(20, agrupados[clave]["cantidad"] + cantidad)
            else:
                agrupados[clave] = {
                    "tipo": ItemPresupuesto.TipoItem.PRODUCTO,
                    "producto": objeto,
                    "servicio": None,
                    "nombre": objeto.nombre,
                    "cantidad": cantidad,
                    "precio_unitario": redondear_usd(objeto.precio_usd),
                    "mano_obra_unitaria": redondear_usd(objeto.mano_obra_usd),
                }

    resultado = []
    for item in agrupados.values():
        item["subtotal"] = redondear_usd(item["precio_unitario"] * item["cantidad"])
        resultado.append(item)
    return resultado


def calcular_totales_presupuesto(
    items,
    *,
    modelo_negocio=Presupuesto.ModeloNegocio.LLAVE_EN_MANO,
    estado_material=Presupuesto.EstadoMaterial.PARCIAL,
    complejidad=Presupuesto.Complejidad.ESTANDAR,
    urgencia=Presupuesto.Urgencia.NORMAL,
    contenido_requerido=None,
):
    """Calcula el desglose completo en USD incluyendo productos, servicios, contenido y mano de obra."""
    contenido_valido = dict(Presupuesto.CONTENIDO_OPCIONES)
    contenido = list(
        dict.fromkeys(c for c in (contenido_requerido or []) if c in contenido_valido)
    )

    subtotal_productos = Decimal("0.00")
    subtotal_servicios = Decimal("0.00")
    mano_obra_items = Decimal("0.00")

    for item in items:
        subtotal = redondear_usd(item["precio_unitario"] * item["cantidad"])
        if item["tipo"] == ItemPresupuesto.TipoItem.SERVICIO:
            subtotal_servicios += subtotal
        else:
            subtotal_productos += subtotal
        mano_obra_items += redondear_usd(item["mano_obra_unitaria"] * item["cantidad"])

    if not items and (contenido or estado_material != Presupuesto.EstadoMaterial.COMPLETO):
        mano_obra_items = MANO_OBRA_MINIMA_A_MEDIDA

    factor_modelo = FACTOR_MODELO_MANO_OBRA.get(modelo_negocio, Decimal("1.00"))
    factor_comp = FACTOR_COMPLEJIDAD.get(complejidad, Decimal("1.00"))
    costo_base_material = COSTO_MATERIAL.get(estado_material, Decimal("0.00"))
    costo_por_bloque = COSTO_POR_BLOQUE_CONTENIDO.get(estado_material, Decimal("45.00"))
    costo_contenido = redondear_usd(
        costo_base_material + (costo_por_bloque * Decimal(len(contenido)))
    )

    mano_obra_base = redondear_usd(mano_obra_items * factor_modelo * factor_comp)
    pct_urgencia = RECARGO_URGENCIA_PCT.get(urgencia, Decimal("0.00"))
    recargo_urgencia = redondear_usd((mano_obra_base + costo_contenido) * pct_urgencia)
    total_mano_obra = redondear_usd(mano_obra_base + costo_contenido + recargo_urgencia)
    total_estimado = redondear_usd(subtotal_productos + subtotal_servicios + total_mano_obra)

    pct_anticipo = PORCENTAJE_ANTICIPO.get(modelo_negocio, Decimal("0.50"))
    anticipo_sugerido = redondear_usd(total_estimado * pct_anticipo)

    return {
        "subtotal_productos": redondear_usd(subtotal_productos),
        "subtotal_servicios": redondear_usd(subtotal_servicios),
        "costo_contenido": costo_contenido,
        "mano_obra_base": mano_obra_base,
        "recargo_urgencia": recargo_urgencia,
        "total_mano_obra": total_mano_obra,
        "total_estimado": total_estimado,
        "anticipo_sugerido": anticipo_sugerido,
    }


def construir_resumen_texto_presupuesto(presupuesto):
    """Genera un resumen limpio en texto plano para guardar en el hilo de mensajería y WhatsApp."""
    lineas = [
        f"PRESUPUESTO {presupuesto.folio} · {presupuesto.get_modelo_negocio_display()}",
    ]
    if presupuesto.empresa_negocio:
        sector = f" ({presupuesto.sector_industria})" if presupuesto.sector_industria else ""
        lineas.append(f"Empresa / Marca: {presupuesto.empresa_negocio}{sector}")
    if presupuesto.objetivo_principal:
        lineas.append(f"Objetivo: {presupuesto.objetivo_principal}")

    items = list(presupuesto.items.all())
    if items:
        lineas.append("")
        lineas.append("Ítems seleccionados:")
        for item in items:
            lineas.append(
                f"• [{item.get_tipo_display()}] {item.nombre} × {item.cantidad} "
                f"(${item.precio_unitario:,.2f} c/u) = ${item.subtotal:,.2f} USD"
            )

    if presupuesto.etiquetas_contenido:
        lineas.append("")
        lineas.append("Contenido solicitado: " + ", ".join(presupuesto.etiquetas_contenido))

    lineas.extend(
        [
            "",
            f"Subtotal productos: {formatear_usd(presupuesto.subtotal_productos)}",
            f"Subtotal servicios: {formatear_usd(presupuesto.subtotal_servicios)}",
            f"Mano de obra base (c/ complejidad): {formatear_usd(presupuesto.mano_obra_base)}",
            f"Preparación de contenido: {formatear_usd(presupuesto.costo_contenido)}",
        ]
    )
    if presupuesto.recargo_urgencia:
        lineas.append(f"Ajuste por plazo: {formatear_usd(presupuesto.recargo_urgencia)}")
    lineas.extend(
        [
            f"Total mano de obra (incl. contenido y plazo): {formatear_usd(presupuesto.total_mano_obra)}",
            f"TOTAL ESTIMADO: {formatear_usd(presupuesto.total_estimado)}",
            f"Anticipo sugerido: {formatear_usd(presupuesto.anticipo_sugerido)}",
        ]
    )
    return "\n".join(lineas)

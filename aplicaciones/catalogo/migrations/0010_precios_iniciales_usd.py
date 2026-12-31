from decimal import Decimal

from django.db import migrations


PRECIOS_INICIALES = {
    "packaging-system-dieline": (Decimal("450.00"), Decimal("180.00"), "unico"),
    "caja-inventario-turnos": (Decimal("980.00"), Decimal("350.00"), "unico"),
    "label-design-vintage": (Decimal("280.00"), Decimal("110.00"), "unico"),
    "erp-crm-automatizaciones": (Decimal("1450.00"), Decimal("520.00"), "hito"),
    "catalogo-web-conectado": (Decimal("650.00"), Decimal("240.00"), "unico"),
    "unboxing-experience": (Decimal("390.00"), Decimal("150.00"), "unico"),
}


def poblar_precios_productos(apps, schema_editor):
    Producto = apps.get_model("catalogo", "Producto")
    for producto in Producto.objects.filter(precio_desde__isnull=True):
        datos = PRECIOS_INICIALES.get(producto.slug)
        if datos:
            precio, mano_obra, modelo = datos
        else:
            precio = Decimal("350.00")
            mano_obra = Decimal("125.00")
            modelo = "unico"
        producto.precio_desde = precio
        if not producto.costo_mano_obra:
            producto.costo_mano_obra = mano_obra
        producto.modelo_cobro = modelo
        producto.save(update_fields=["precio_desde", "costo_mano_obra", "modelo_cobro"])


class Migration(migrations.Migration):
    dependencies = [
        ("catalogo", "0009_producto_costo_mano_obra_producto_modelo_cobro_and_more"),
    ]

    operations = [
        migrations.RunPython(poblar_precios_productos, migrations.RunPython.noop),
    ]

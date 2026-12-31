from django.db import migrations


def crear_catalogo_demo(apps, schema_editor):
    Categoria = apps.get_model("catalogo", "Categoria")
    Producto = apps.get_model("catalogo", "Producto")

    categorias = {
        "packaging": "Packaging & diseño",
        "sistemas-empresariales": "Sistemas empresariales",
        "experiencia-digital": "Experiencia digital",
    }
    guardadas = {
        slug: Categoria.objects.get_or_create(
            slug=slug,
            defaults={"nombre": nombre},
        )[0]
        for slug, nombre in categorias.items()
    }
    productos = [
        {
            "slug": "packaging-system-dieline",
            "nombre": "Packaging system + dieline",
            "categoria": guardadas["packaging"],
            "resumen": "Una familia de empaques coherente, lista para pasar del plano a producción.",
            "descripcion": "Diseño estructural y visual del empaque. Incluye exploración de dieline, sistema gráfico, adaptación de formatos y archivos preparados para producción. Materiales, tirajes y alcances se definen en la propuesta.",
            "estilo": "packaging",
            "destacado": True,
            "orden": 1,
        },
        {
            "slug": "caja-inventario-turnos",
            "nombre": "Caja, inventario & turnos",
            "categoria": guardadas["sistemas-empresariales"],
            "resumen": "Visibilidad de ventas, existencias y equipo desde una operación conectada.",
            "descripcion": "Diseño e integración de flujos para punto de venta, inventario y turnos del equipo. Revisamos tu operación actual antes de recomendar herramientas e implementación.",
            "estilo": "systems",
            "destacado": True,
            "orden": 2,
        },
        {
            "slug": "label-design-vintage",
            "nombre": "Label design vintage",
            "categoria": guardadas["packaging"],
            "resumen": "Una etiqueta con carácter, historia y jerarquía clara en anaquel.",
            "descripcion": "Dirección visual, diseño de etiqueta, composición tipográfica y preparación de artes finales. Adaptaciones regulatorias y de impresión se acuerdan según producto y mercado.",
            "estilo": "label",
            "destacado": True,
            "orden": 3,
        },
        {
            "slug": "erp-crm-automatizaciones",
            "nombre": "ERP, CRM & automatizaciones",
            "categoria": guardadas["sistemas-empresariales"],
            "resumen": "Procesos, ventas y datos trabajando como un mismo sistema.",
            "descripcion": "Mapeo de procesos, evaluación de herramientas y automatizaciones para reducir trabajo manual. Integridad de datos, permisos, responsables e hitos forman parte del alcance.",
            "estilo": "systems",
            "destacado": False,
            "orden": 4,
        },
        {
            "slug": "catalogo-web-conectado",
            "nombre": "Catálogo web conectado",
            "categoria": guardadas["experiencia-digital"],
            "resumen": "Una experiencia digital clara, conectada a tus productos y canales.",
            "descripcion": "Arquitectura de catálogo, diseño responsive y definición de integraciones para publicar y mantener productos. La funcionalidad de pagos, logística y plataformas externas se cotiza de acuerdo al proyecto.",
            "estilo": "digital",
            "destacado": False,
            "orden": 5,
        },
        {
            "slug": "unboxing-experience",
            "nombre": "Unboxing experience",
            "categoria": guardadas["packaging"],
            "resumen": "Del primer contacto al momento de abrir: una experiencia pensada completa.",
            "descripcion": "Diseño de la secuencia de apertura, materiales, insertos y mensajes de marca dentro del empaque. Prototipamos la experiencia antes de cerrar especificaciones de producción.",
            "estilo": "packaging",
            "destacado": False,
            "orden": 6,
        },
    ]

    for producto in productos:
        Producto.objects.get_or_create(slug=producto["slug"], defaults=producto)


class Migration(migrations.Migration):

    dependencies = [
        ("catalogo", "0003_producto"),
    ]

    operations = [
        migrations.RunPython(crear_catalogo_demo, migrations.RunPython.noop),
    ]

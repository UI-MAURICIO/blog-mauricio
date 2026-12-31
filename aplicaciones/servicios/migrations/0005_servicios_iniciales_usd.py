from decimal import Decimal

from django.db import migrations
from django.utils import timezone


SERVICIOS_INICIALES = (
    {
        "slug": "identidad-visual-estrategia-marca",
        "titulo": "Identidad visual y estrategia de marca",
        "resumen": "Sistema gráfico completo, paleta editorial, tipografía, guías de uso y aplicaciones comerciales listas para producir.",
        "descripcion": (
            "Definimos la identidad visual y el posicionamiento de tu marca desde la raíz.\n\n"
            "Incluye arquitectura de marca, logotipo principal y variantes, paleta de color, "
            "sistema tipográfico, manual de uso y piezas clave para empaque y entorno digital."
        ),
        "modalidad": "remoto",
        "precio_desde": Decimal("350.00"),
        "costo_mano_obra": Decimal("140.00"),
        "modelo_cobro": "unico",
    },
    {
        "slug": "implementacion-despliegue-proxmox-servidores",
        "titulo": "Implementación y despliegue en servidor / Proxmox",
        "resumen": "Arquitectura de producción dedicada con Proxmox, PostgreSQL, Nginx, SSL, copias de seguridad y endurecimiento de seguridad.",
        "descripcion": (
            "Llevamos tu plataforma web o sistema empresarial a producción sobre servidor dedicado o Proxmox VE.\n\n"
            "Incluye aprovisionamiento de contenedores/VM, Nginx con HTTPS, Gunicorn, PostgreSQL, "
            "protección contra fuerza bruta y backups automatizados."
        ),
        "modalidad": "hibrido",
        "precio_desde": Decimal("420.00"),
        "costo_mano_obra": Decimal("220.00"),
        "modelo_cobro": "unico",
    },
    {
        "slug": "desarrollo-integracion-sistemas-medida",
        "titulo": "Desarrollo e integración de sistemas a medida",
        "resumen": "Módulos personalizados, paneles de control por roles, automatización de pedidos, WhatsApp, correo SMTP y APIs.",
        "descripcion": (
            "Construimos e integramos herramientas a la medida de tu operación comercial.\n\n"
            "Incluye análisis de flujos, arquitectura de roles, paneles operativos, "
            "integración con canales de mensajería y pruebas de rendimiento."
        ),
        "modalidad": "remoto",
        "precio_desde": Decimal("750.00"),
        "costo_mano_obra": Decimal("320.00"),
        "modelo_cobro": "unico",
    },
    {
        "slug": "produccion-contenido-editorial-multimedia",
        "titulo": "Producción de contenido editorial y multimedia",
        "resumen": "Redacción comercial, curaduría visual, piezas de catálogo, video corto y optimización de activos para web y redes.",
        "descripcion": (
            "Preparamos el contenido real que da vida a tu web, catálogo y presentaciones comerciales.\n\n"
            "Incluye estructura de textos persuasivos, fichas de productos, piezas audiovisuales "
            "optimizadas para carga rápida y guías para redes sociales."
        ),
        "modalidad": "hibrido",
        "precio_desde": Decimal("300.00"),
        "costo_mano_obra": Decimal("150.00"),
        "modelo_cobro": "mensual",
    },
)


def poblar_servicios_iniciales(apps, schema_editor):
    Servicio = apps.get_model("servicios", "Servicio")
    if Servicio.objects.exists():
        return
    ahora = timezone.now()
    for datos in SERVICIOS_INICIALES:
        Servicio.objects.create(
            estado="publicado",
            fecha_publicacion=ahora,
            **datos,
        )


class Migration(migrations.Migration):
    dependencies = [
        ("servicios", "0004_servicio_costo_mano_obra_servicio_modelo_cobro_and_more"),
    ]

    operations = [
        migrations.RunPython(poblar_servicios_iniciales, migrations.RunPython.noop),
    ]

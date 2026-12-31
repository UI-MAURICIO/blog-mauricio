"""Verificador integral de punta a punta para pre-despliegue y monitoreo."""

import json
import os
import re
from pathlib import Path
from urllib.parse import parse_qsl, urlparse

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.test import Client
from django.urls import reverse

from aplicaciones.catalogo.agente_faq import diagnosticar_agentes_sistema
from aplicaciones.catalogo.models import Producto, Recurso
from aplicaciones.contacto.canales import obtener_redes_publicas
from aplicaciones.contacto.models import MensajeContacto, Presupuesto
from aplicaciones.pagos.models import ConfiguracionPago, Pago
from aplicaciones.proyectos.models import Proyecto
from aplicaciones.publicaciones.models import Publicacion
from aplicaciones.servicios.models import Servicio


class Command(BaseCommand):
    help = "Audita configuración, base de datos, redes, agentes, rutas, JSON-LD y pagos."

    def add_arguments(self, parser):
        parser.add_argument(
            "--strict",
            action="store_true",
            help="Falla con error si detecta algún problema crítico.",
        )

    def handle(self, *args, **options):
        strict = bool(options.get("strict"))
        errores = []
        advertencias = []

        self.stdout.write("=== 1. Configuración, dominio y variables ===")
        site_url = (getattr(settings, "SITE_CANONICAL_URL", "") or "").strip()
        self.stdout.write(f"SITE_CANONICAL_URL: {site_url}")
        self.stdout.write(f"ALLOWED_HOSTS: {settings.ALLOWED_HOSTS}")
        self.stdout.write(
            f"CSRF_TRUSTED_ORIGINS: {getattr(settings, 'CSRF_TRUSTED_ORIGINS', [])}"
        )
        inseguros = ("localhost", "127.0.0.1", "192.168.", "10.", "172.")
        if not site_url.startswith("https://") or any(h in site_url for h in inseguros):
            advertencias.append(
                f"SITE_CANONICAL_URL ({site_url}) no es un dominio HTTPS público."
            )
        claves_revisar = (
            "DJANGO_SECRET_KEY",
            "WHATSAPP_ACCESS_TOKEN",
            "WHATSAPP_PHONE_NUMBER_ID",
            "TELEGRAM_BOT_TOKEN",
            "TELEGRAM_CHAT_ID",
            "NTFY_TOPIC_URL",
            "DJANGO_EMAIL_HOST_PASSWORD",
            "GEMINI_API_KEY",
            "STRIPE_SECRET_KEY",
            "PAYPAL_CLIENT_SECRET",
            "CLOUDFLARE_TUNNEL_TOKEN",
        )
        sospechosos = []
        for clave in claves_revisar:
            valor = (os.environ.get(clave) or "").strip().lower()
            if valor and any(
                p in valor
                for p in ("tu_", "example", "changeme", "placeholder", "xxx", "your_", "aqui")
            ):
                sospechosos.append(clave)
        if sospechosos:
            errores.append(f"Variables con valor placeholder detectadas: {sospechosos}")
        else:
            self.stdout.write(self.style.SUCCESS("Sin placeholders en variables de entorno."))

        self.stdout.write("\n=== 2. Integridad de base de datos y multimedia ===")
        faltantes = []
        for recurso in Recurso.objects.all():
            if not recurso.archivo:
                faltantes.append(f"Recurso #{recurso.pk} sin archivo")
            elif not (Path(settings.MEDIA_ROOT) / recurso.archivo.name).exists():
                faltantes.append(f"Recurso #{recurso.pk} archivo ausente: {recurso.archivo.name}")
        comprobantes_faltantes = []
        for pago in Pago.objects.exclude(comprobante=""):
            if not (Path(settings.MEDIA_ROOT) / pago.comprobante.name).exists():
                comprobantes_faltantes.append(
                    f"Pago #{pago.pk} comprobante ausente: {pago.comprobante.name}"
                )
        self.stdout.write(
            f"Productos activos: {Producto.objects.filter(activo=True).count()} | "
            f"Servicios publicados: {Servicio.objects.publicados().count()} | "
            f"Publicaciones: {Publicacion.objects.publicados().count()} | "
            f"Proyectos: {Proyecto.objects.publicados().count()} | "
            f"Recursos: {Recurso.objects.count()} | "
            f"Mensajes: {MensajeContacto.objects.count()} | "
            f"Presupuestos: {Presupuesto.objects.count()} | "
            f"Pagos: {Pago.objects.count()}"
        )
        if faltantes:
            errores.append(f"Recursos multimedia faltantes: {faltantes}")
        if comprobantes_faltantes:
            errores.append(f"Comprobantes de pago faltantes: {comprobantes_faltantes}")

        self.stdout.write("\n=== 3. Redes sociales públicas ===")
        _, redes = obtener_redes_publicas()
        for red in redes:
            url = red["url"]
            parsed = urlparse(url)
            if parsed.scheme not in ("https", "mailto"):
                errores.append(f"Red {red['clave']} usa esquema inválido: {url}")
            if parsed.query:
                params = {k.lower() for k, _ in parse_qsl(parsed.query)}
                basura = [p for p in params if p.startswith("utm_") or p in {"_r", "_t", "igsh", "fbclid", "si"}]
                if basura:
                    errores.append(f"Red {red['clave']} contiene parámetros de rastreo: {basura}")
            self.stdout.write(f"  - {red['clave']:10s} -> {url}")

        self.stdout.write("\n=== 4. Diagnóstico de los 5 agentes del sistema ===")
        agentes = diagnosticar_agentes_sistema()
        for ag in agentes:
            self.stdout.write(f"  - {ag['id']:24s} | {ag['estado']:9s} | {ag['etiqueta_estado']}")

        usar_ssl = bool(getattr(settings, "SECURE_SSL_REDIRECT", False))
        host_canonico = urlparse(site_url).hostname or ""
        if host_canonico and host_canonico in settings.ALLOWED_HOSTS:
            cliente_host = host_canonico
        else:
            cliente_host = "127.0.0.1"
        cliente = Client(HTTP_HOST=cliente_host)
        extra_req = {"secure": usar_ssl}
        pruebas_agente = [
            ("producto", "Necesito packaging"),
            ("servicio", "Necesito despliegue en Proxmox"),
            ("faq", "¿Qué métodos de pago aceptan?"),
            ("xss", "<script>alert(1)</script>"),
        ]
        for etiqueta, pregunta in pruebas_agente:
            resp = cliente.post(
                reverse("catalogo:agente_chat"),
                data=json.dumps({"mensaje": pregunta, "seleccion": []}),
                content_type="application/json",
                **extra_req,
            )
            if resp.status_code != 200:
                errores.append(f"Agente ({etiqueta}) respondió HTTP {resp.status_code}")
                continue
            datos = resp.json()
            if etiqueta == "faq" and (datos.get("faq") or {}).get("id") != "metodos-pago":
                errores.append("Agente FAQ no detectó consulta de métodos de pago.")
            if etiqueta == "servicio":
                if not datos.get("servicios"):
                    advertencias.append("No se encontró servicio para 'Proxmox' en la BD actual.")
                elif datos.get("productos"):
                    errores.append("Interferencia: el agente devolvió productos de relleno en consulta de servicio.")
            if "<script>" in str(datos.get("respuesta", "")).lower():
                errores.append("El agente devolvió una etiqueta <script> sin sanear.")

        self.stdout.write("\n=== 5. Crawl de rutas públicas, SEO, JSON-LD y media ===")
        rutas = [
            "/", "/catalogo/", "/catalogo/galeria/", "/publicaciones/", "/proyectos/",
            "/servicios/", "/contacto/", "/buscar/?q=packaging", "/robots.txt",
            "/sitemap.xml", "/favicon.ico", "/healthz/",
            "/cuenta/iniciar-sesion/", "/cuenta/registro/",
            "/panel/iniciar-sesion/", "/admin/login/",
        ]
        rutas.extend(p.get_absolute_url() for p in Producto.objects.filter(activo=True))
        rutas.extend(s.get_absolute_url() for s in Servicio.objects.publicados())
        rutas.extend(pub.get_absolute_url() for pub in Publicacion.objects.publicados())
        rutas.extend(pr.get_absolute_url() for pr in Proyecto.objects.publicados())

        revisadas = 0
        for ruta in rutas:
            revisadas += 1
            resp = cliente.get(ruta, **extra_req)
            if resp.status_code not in (200, 301, 302):
                errores.append(f"Ruta {ruta} devolvió HTTP {resp.status_code}")
                continue
            if resp.status_code != 200:
                continue
            cuerpo = resp.content.decode("utf-8", errors="ignore")
            if site_url.startswith("https://") and "192.168." in cuerpo:
                errores.append(f"Fuga de IP LAN 192.168.x en {ruta}")
            if "text/html" in resp.get("Content-Type", ""):
                for idx, bloque in enumerate(
                    re.findall(r'<script type="application/ld\+json">(.*?)</script>', cuerpo, re.S)
                ):
                    try:
                        json.loads(bloque)
                    except json.JSONDecodeError as exc:
                        errores.append(f"JSON-LD inválido en {ruta} bloque #{idx}: {exc}")
                if re.search(r'<(?:img|source)[^>]*\bsrc=["\']\s*["\']', cuerpo, re.I):
                    errores.append(f"Etiqueta <img>/<source> con src vacío en {ruta}")
        self.stdout.write(f"Rutas revisadas: {revisadas}")

        self.stdout.write("\n=== 6. Estado de pasarelas de pago ===")
        cfg_pago = ConfiguracionPago.objects.filter(pk=1).first()
        if cfg_pago:
            metodos = {
                k: getattr(cfg_pago, k)
                for k in (
                    "zelle_activo",
                    "pago_movil_activo",
                    "transferencia_activo",
                    "paypal_activo",
                    "stripe_activo",
                    "ubii_activo",
                )
            }
            self.stdout.write(f"Métodos activos en BD: {metodos}")
        else:
            advertencias.append("ConfiguracionPago (pk=1) no existe aún.")
        stripe_ok = bool((getattr(settings, "STRIPE_SECRET_KEY", "") or "").strip())
        paypal_ok = bool(
            (getattr(settings, "PAYPAL_CLIENT_ID", "") or "").strip()
            and (getattr(settings, "PAYPAL_CLIENT_SECRET", "") or "").strip()
        )
        self.stdout.write(
            f"Stripe real: {stripe_ok} | PayPal real: {paypal_ok} "
            f"(modo {getattr(settings, 'PAYPAL_MODE', 'sandbox')})"
        )

        self.stdout.write("\n=== RESUMEN FINAL ===")
        for adv in advertencias:
            self.stdout.write(self.style.WARNING(f"[AVISO] {adv}"))
        for err in errores:
            self.stdout.write(self.style.ERROR(f"[ERROR] {err}"))

        if not errores:
            self.stdout.write(
                self.style.SUCCESS(
                    f"Verificación completada: 0 errores, {len(advertencias)} aviso(s)."
                )
            )
        elif strict:
            raise CommandError(
                f"La verificación estricta falló con {len(errores)} error(es)."
            )

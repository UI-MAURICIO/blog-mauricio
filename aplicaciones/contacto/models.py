from decimal import Decimal
import uuid

from django.conf import settings
from django.db import models
from django.urls import reverse


class MensajeContacto(models.Model):
    class Estado(models.TextChoices):
        NUEVO = "nuevo", "Nuevo"
        LEIDO = "leido", "Leído"
        RESPONDIDO = "respondido", "Respondido"

    class CanalPreferido(models.TextChoices):
        PLATAFORMA = "plataforma", "Mensajería del sitio"
        CORREO = "correo", "Correo electrónico"
        WHATSAPP = "whatsapp", "WhatsApp"
        RED_SOCIAL = "red_social", "Red social"

    cliente = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="solicitudes_contacto",
        verbose_name="cliente",
    )
    producto = models.ForeignKey(
        "catalogo.Producto",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="consultas_contacto",
        verbose_name="solución del catálogo",
    )
    nombre = models.CharField(max_length=100)
    correo = models.EmailField()
    telefono_whatsapp = models.CharField("WhatsApp / teléfono", max_length=32, blank=True)
    red_social = models.CharField("red social", max_length=160, blank=True)
    canal_preferido = models.CharField(
        "canal preferido",
        max_length=20,
        choices=CanalPreferido.choices,
        default=CanalPreferido.PLATAFORMA,
        db_index=True,
    )
    asunto = models.CharField(max_length=150)
    mensaje = models.TextField(max_length=5000)
    estado = models.CharField(
        max_length=12,
        choices=Estado.choices,
        default=Estado.NUEVO,
        db_index=True,
    )
    recibido = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-recibido"]
        verbose_name = "mensaje de contacto"
        verbose_name_plural = "mensajes de contacto"

    def __str__(self):
        return f"{self.asunto} — {self.nombre}"


class RespuestaMensaje(models.Model):
    """Mensaje dentro de un hilo bidireccional entre el cliente y el equipo."""

    class Origen(models.TextChoices):
        CLIENTE = "cliente", "Cliente"
        EQUIPO = "equipo", "Equipo"

    solicitud = models.ForeignKey(
        MensajeContacto,
        on_delete=models.CASCADE,
        related_name="respuestas",
        verbose_name="solicitud",
    )
    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="respuestas_mensajes",
        verbose_name="autor",
    )
    origen = models.CharField(
        "origen",
        max_length=20,
        choices=Origen.choices,
        default=Origen.EQUIPO,
    )
    canal_entrega = models.CharField(
        "canal",
        max_length=20,
        choices=MensajeContacto.CanalPreferido.choices,
        default=MensajeContacto.CanalPreferido.PLATAFORMA,
    )
    cuerpo = models.TextField("mensaje", max_length=5000)
    enviado_por_correo = models.BooleanField("notificado por correo", default=False)
    leido_en = models.DateTimeField("leído en", null=True, blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["creado"]
        verbose_name = "respuesta de mensaje"
        verbose_name_plural = "respuestas de mensajes"

    def __str__(self):
        return f"{self.get_origen_display()} · {self.solicitud.asunto}"


class Presupuesto(models.Model):
    """Presupuesto comercial estructurado en USD con productos, servicios y mano de obra."""

    class ModeloNegocio(models.TextChoices):
        LLAVE_EN_MANO = "llave_en_mano", "Proyecto llave en mano (50% inicio · 50% entrega)"
        POR_FASES = "por_fases", "Implementación por fases / hitos (35% inicio)"
        RETAINER = "retainer", "Plan mensual evolutivo y soporte"
        MVP = "mvp", "Lanzamiento rápido MVP (enfoque ágil)"

    class EstadoMaterial(models.TextChoices):
        COMPLETO = "completo", "Ya cuento con textos, logo e imágenes listas"
        PARCIAL = "parcial", "Tengo material parcial (requiere curaduría · +$90)"
        DESDE_CERO = "desde_cero", "Necesito creación de contenido desde cero (+$180)"

    class Complejidad(models.TextChoices):
        ESTANDAR = "estandar", "Estándar (alcance directo · ×1.0)"
        INTERMEDIA = "intermedia", "Intermedia (integraciones / flujos · ×1.20)"
        AVANZADA = "avanzada", "Avanzada (desarrollo e ingeniería a medida · ×1.45)"

    class Urgencia(models.TextChoices):
        NORMAL = "normal", "Plazo estándar (3 a 5 semanas · sin recargo)"
        PRIORITARIA = "prioritaria", "Prioritaria (2 semanas · +15% mano de obra)"
        EXPRESS = "express", "Express (7 a 10 días · +30% mano de obra)"

    CONTENIDO_OPCIONES = (
        ("branding", "Identidad visual / branding y línea gráfica"),
        ("copywriting", "Redacción comercial y estructura de textos"),
        ("multimedia", "Producción fotográfica, video o piezas de empaque"),
        ("catalogo_tienda", "Catálogo comercial, precios y carrito de cotización"),
        ("canales_sociales", "Integración con WhatsApp, correo y redes sociales"),
        ("panel_roles", "Panel administrativo, roles y gestión interna"),
        ("seo_analitica", "SEO técnico, analítica y optimización de carga"),
    )

    token = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    solicitud = models.OneToOneField(
        MensajeContacto,
        on_delete=models.CASCADE,
        related_name="presupuesto",
        null=True,
        blank=True,
        verbose_name="solicitud asociada",
    )
    cliente = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="presupuestos",
        verbose_name="cliente",
    )
    modelo_negocio = models.CharField(
        "modelo de negocio",
        max_length=24,
        choices=ModeloNegocio.choices,
        default=ModeloNegocio.LLAVE_EN_MANO,
    )
    empresa_negocio = models.CharField("empresa o marca", max_length=140, blank=True)
    sector_industria = models.CharField("sector o giro comercial", max_length=120, blank=True)
    objetivo_principal = models.CharField("objetivo principal", max_length=240, blank=True)
    contenido_requerido = models.JSONField("contenido deseado", default=list, blank=True)
    estado_material = models.CharField(
        "estado del contenido actual",
        max_length=20,
        choices=EstadoMaterial.choices,
        default=EstadoMaterial.PARCIAL,
    )
    complejidad = models.CharField(
        "nivel de complejidad",
        max_length=20,
        choices=Complejidad.choices,
        default=Complejidad.ESTANDAR,
    )
    urgencia = models.CharField(
        "plazo y urgencia",
        max_length=20,
        choices=Urgencia.choices,
        default=Urgencia.NORMAL,
    )
    referencias_visuales = models.TextField("referencias visuales o enlaces", max_length=1500, blank=True)
    notas_alcance = models.TextField("detalles adicionales del alcance", max_length=3000, blank=True)
    subtotal_productos = models.DecimalField("subtotal productos (USD)", max_digits=12, decimal_places=2, default=Decimal("0.00"))
    subtotal_servicios = models.DecimalField("subtotal servicios (USD)", max_digits=12, decimal_places=2, default=Decimal("0.00"))
    costo_contenido = models.DecimalField("preparación de contenido (USD)", max_digits=12, decimal_places=2, default=Decimal("0.00"))
    mano_obra_base = models.DecimalField("mano de obra base (USD)", max_digits=12, decimal_places=2, default=Decimal("0.00"))
    recargo_urgencia = models.DecimalField("ajuste por plazo (USD)", max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_mano_obra = models.DecimalField("total mano de obra (USD)", max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_estimado = models.DecimalField("total estimado (USD)", max_digits=12, decimal_places=2, default=Decimal("0.00"))
    anticipo_sugerido = models.DecimalField("anticipo sugerido (USD)", max_digits=12, decimal_places=2, default=Decimal("0.00"))
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-creado"]
        verbose_name = "presupuesto"
        verbose_name_plural = "presupuestos"

    @property
    def folio(self):
        return f"PRES-{self.pk:04d}" if self.pk else "PRES-BORRADOR"

    @property
    def etiquetas_contenido(self):
        mapa = dict(self.CONTENIDO_OPCIONES)
        return [mapa[clave] for clave in (self.contenido_requerido or []) if clave in mapa]

    def get_absolute_url(self):
        return reverse(
            "contacto:presupuesto_detalle",
            kwargs={"pk": self.pk, "token": self.token},
        )

    def __str__(self):
        return f"{self.folio} — ${self.total_estimado} USD"


class ItemPresupuesto(models.Model):
    class TipoItem(models.TextChoices):
        PRODUCTO = "producto", "Producto"
        SERVICIO = "servicio", "Servicio"

    presupuesto = models.ForeignKey(
        Presupuesto,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="presupuesto",
    )
    tipo = models.CharField("tipo", max_length=16, choices=TipoItem.choices)
    producto = models.ForeignKey(
        "catalogo.Producto",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="items_presupuesto",
    )
    servicio = models.ForeignKey(
        "servicios.Servicio",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="items_presupuesto",
    )
    nombre = models.CharField("concepto", max_length=180)
    cantidad = models.PositiveSmallIntegerField("cantidad", default=1)
    precio_unitario = models.DecimalField("precio unitario (USD)", max_digits=10, decimal_places=2, default=Decimal("0.00"))
    mano_obra_unitaria = models.DecimalField("mano de obra unitaria (USD)", max_digits=10, decimal_places=2, default=Decimal("0.00"))
    subtotal = models.DecimalField("subtotal (USD)", max_digits=12, decimal_places=2, default=Decimal("0.00"))

    class Meta:
        ordering = ["id"]
        verbose_name = "ítem de presupuesto"
        verbose_name_plural = "ítems de presupuesto"

    def __str__(self):
        return f"{self.nombre} × {self.cantidad} (${self.subtotal} USD)"


class ConfiguracionRedes(models.Model):
    """Redes sociales y canales públicos administrables desde el panel de Impulso Digital."""

    whatsapp_numero = models.CharField(
        "WhatsApp del estudio (con código de país)",
        max_length=32,
        blank=True,
        help_text="Ej. 584241337866. Si se deja vacío usa STUDIO_WHATSAPP_NUMBER del servidor.",
    )
    whatsapp_mensaje = models.CharField(
        "mensaje predeterminado de WhatsApp",
        max_length=200,
        blank=True,
        default="Hola, quiero información sobre sus servicios.",
    )
    instagram = models.CharField(
        "Instagram (@usuario o URL)",
        max_length=200,
        blank=True,
        help_text="Ej. @impulsodigital o https://instagram.com/impulsodigital",
    )
    telegram = models.CharField(
        "Telegram (@usuario o URL)",
        max_length=200,
        blank=True,
        help_text="Ej. @impulsodigital o https://t.me/impulsodigital",
    )
    facebook = models.CharField(
        "Facebook (página o URL)",
        max_length=200,
        blank=True,
    )
    tiktok = models.CharField(
        "TikTok (@usuario o URL)",
        max_length=200,
        blank=True,
    )
    linkedin = models.CharField(
        "LinkedIn (URL completa)",
        max_length=200,
        blank=True,
    )
    youtube = models.CharField(
        "YouTube (canal o URL)",
        max_length=200,
        blank=True,
    )
    x_twitter = models.CharField(
        "X / Twitter (@usuario o URL)",
        max_length=200,
        blank=True,
    )
    correo_publico = models.EmailField(
        "correo público de atención",
        blank=True,
    )
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "redes sociales y canales"
        verbose_name_plural = "redes sociales y canales"

    @classmethod
    def obtener(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self):
        return "Redes sociales y canales públicos"

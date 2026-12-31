from decimal import Decimal
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.urls import reverse


class ConfiguracionPago(models.Model):
    """Configuración administrable de la pasarela híbrida de Impulso Digital."""

    stripe_activo = models.BooleanField("Stripe (Tarjetas / Apple Pay)", default=True)
    paypal_activo = models.BooleanField("PayPal (Cuenta y tarjetas USD)", default=True)
    zelle_activo = models.BooleanField("Zelle (USD directo)", default=True)
    binance_activo = models.BooleanField("Binance Pay / USDT", default=True)
    pago_movil_activo = models.BooleanField("Pago Móvil (Bs.)", default=True)
    transferencia_activo = models.BooleanField("Transferencia bancaria", default=True)
    ubii_activo = models.BooleanField("Ubii Pagos / Ubii App", default=True)

    modo_sandbox = models.BooleanField(
        "modo pruebas / sandbox automático",
        default=True,
        help_text=(
            "Cuando Stripe o PayPal no tienen claves reales en .env, habilita "
            "el simulador de checkout local para probar todo el flujo."
        ),
    )
    tasa_cambio_ves = models.DecimalField(
        "tasa referencial Bs. por USD (opcional)",
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text="Si es mayor que 0, muestra el monto referencial en bolívares para Pago Móvil y Transferencia.",
    )

    zelle_titular = models.CharField("titular Zelle", max_length=120, default="Impulso Digital Studio", blank=True)
    zelle_correo = models.EmailField("correo Zelle", default="pagos@impulsodigital.com.de", blank=True)

    binance_id = models.CharField("Binance Pay ID / correo", max_length=120, default="ImpulsoDigital-Pay", blank=True)
    binance_red = models.CharField("red USDT / nota", max_length=120, default="Binance Pay ID o USDT (TRC20 / BEP20)", blank=True)

    pago_movil_banco = models.CharField("banco Pago Móvil", max_length=100, default="Banesco / Mercantil", blank=True)
    pago_movil_telefono = models.CharField("teléfono Pago Móvil", max_length=32, default="0424-1337866", blank=True)
    pago_movil_documento = models.CharField("cédula / RIF Pago Móvil", max_length=32, default="V-00000000", blank=True)

    transferencia_banco = models.CharField("banco transferencia", max_length=100, default="Cuenta empresarial", blank=True)
    transferencia_cuenta = models.CharField("número de cuenta", max_length=64, blank=True)
    transferencia_titular = models.CharField("titular de la cuenta", max_length=120, default="Impulso Digital", blank=True)
    transferencia_documento = models.CharField("RIF / documento", max_length=32, blank=True)

    ubii_comercio = models.CharField("comercio / titular Ubii", max_length=120, default="Impulso Digital", blank=True)
    ubii_identificador = models.CharField(
        "teléfono, correo o enlace Ubii Pagos",
        max_length=160,
        default="0424-1337866",
        blank=True,
    )
    ubii_nota = models.CharField(
        "detalle / modalidad Ubii",
        max_length=140,
        default="Ubii App · Pago Móvil / Tarjeta / Link de pago",
        blank=True,
    )

    instrucciones_adicionales = models.TextField(
        "instrucciones generales",
        max_length=1500,
        blank=True,
        default=(
            "Todos los pagos quedan vinculados a tu folio de presupuesto. "
            "Los cobros con Stripe y PayPal se aprueban automáticamente; los pagos directos "
            "se verifican en menos de 2 horas hábiles tras adjuntar la referencia."
        ),
    )
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "configuración de pasarela"
        verbose_name_plural = "configuración de pasarela"

    @classmethod
    def obtener(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def metodos_activos(self):
        activos = []
        if self.stripe_activo:
            activos.append(Pago.Metodo.STRIPE)
        if self.paypal_activo:
            activos.append(Pago.Metodo.PAYPAL)
        if self.zelle_activo:
            activos.append(Pago.Metodo.ZELLE)
        if self.binance_activo:
            activos.append(Pago.Metodo.BINANCE)
        if self.pago_movil_activo:
            activos.append(Pago.Metodo.PAGO_MOVIL)
        if self.transferencia_activo:
            activos.append(Pago.Metodo.TRANSFERENCIA)
        if self.ubii_activo:
            activos.append(Pago.Metodo.UBII)
        return activos

    def __str__(self):
        return "Configuración de pasarela híbrida"


class Pago(models.Model):
    """Registro auditable de pagos automáticos y manuales ligados a un presupuesto."""

    MAX_BYTES_COMPROBANTE = 10 * 1024 * 1024

    class Modalidad(models.TextChoices):
        ANTICIPO = "anticipo", "Anticipo sugerido"
        TOTAL = "total", "Pago total (100%)"
        SALDO = "saldo", "Saldo pendiente"

    class Metodo(models.TextChoices):
        STRIPE = "stripe", "Stripe · Tarjeta / Apple Pay"
        PAYPAL = "paypal", "PayPal · Cuenta o tarjeta USD"
        ZELLE = "zelle", "Zelle (USD)"
        BINANCE = "binance", "Binance Pay / USDT"
        PAGO_MOVIL = "pago_movil", "Pago Móvil (Bs.)"
        TRANSFERENCIA = "transferencia", "Transferencia bancaria"
        UBII = "ubii", "Ubii Pagos / Ubii App"

    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente de pago"
        EN_REVISION = "en_revision", "En revisión (comprobante enviado)"
        APROBADO = "aprobado", "Aprobado y confirmado"
        RECHAZADO = "rechazado", "Rechazado"
        CANCELADO = "cancelado", "Cancelado"
        REEMBOLSADO = "reembolsado", "Reembolsado"

    METODOS_AUTOMATICOS = frozenset({Metodo.STRIPE, Metodo.PAYPAL})
    METODOS_MANUALES = frozenset(
        {
            Metodo.ZELLE,
            Metodo.BINANCE,
            Metodo.PAGO_MOVIL,
            Metodo.TRANSFERENCIA,
            Metodo.UBII,
        }
    )

    token = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    presupuesto = models.ForeignKey(
        "contacto.Presupuesto",
        on_delete=models.CASCADE,
        related_name="pagos",
        verbose_name="presupuesto",
    )
    cliente = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pagos",
        verbose_name="cliente",
    )
    modalidad = models.CharField(
        "modalidad de pago",
        max_length=16,
        choices=Modalidad.choices,
        default=Modalidad.ANTICIPO,
    )
    metodo = models.CharField(
        "método de pago",
        max_length=20,
        choices=Metodo.choices,
        db_index=True,
    )
    estado = models.CharField(
        "estado",
        max_length=16,
        choices=Estado.choices,
        default=Estado.PENDIENTE,
        db_index=True,
    )
    monto_usd = models.DecimalField(
        "monto (USD)",
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    moneda = models.CharField("moneda", max_length=8, default="USD")
    monto_referencia_local = models.DecimalField(
        "referencia local (Bs.)",
        max_digits=16,
        decimal_places=2,
        null=True,
        blank=True,
    )
    referencia_externa = models.CharField(
        "referencia / ID de transacción",
        max_length=180,
        blank=True,
        db_index=True,
    )
    titular_origen = models.CharField(
        "titular / correo / teléfono emisor",
        max_length=140,
        blank=True,
    )
    comprobante = models.FileField(
        "comprobante de pago",
        upload_to="pagos/comprobantes/%Y/%m/",
        blank=True,
        validators=[
            FileExtensionValidator(
                allowed_extensions=["jpg", "jpeg", "png", "webp", "pdf"]
            )
        ],
    )
    notas_cliente = models.TextField("notas del cliente", max_length=1500, blank=True)
    notas_internas = models.TextField("notas de conciliación", max_length=1500, blank=True)
    es_sandbox = models.BooleanField("transacción sandbox", default=False)
    verificado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pagos_verificados",
        verbose_name="verificado por",
    )
    verificado_en = models.DateTimeField("verificado en", null=True, blank=True)
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-creado"]
        verbose_name = "pago"
        verbose_name_plural = "pagos"
        indexes = [
            models.Index(fields=["estado", "-creado"], name="pago_estado_creado"),
            models.Index(fields=["presupuesto", "estado"], name="pago_presupuesto_estado"),
        ]

    def clean(self):
        super().clean()
        if self.monto_usd is not None and self.monto_usd < Decimal("0.00"):
            raise ValidationError({"monto_usd": "El monto no puede ser negativo."})
        if self.comprobante:
            try:
                tamano = self.comprobante.size
            except (OSError, ValueError):
                tamano = 0
            if tamano > self.MAX_BYTES_COMPROBANTE:
                raise ValidationError(
                    {"comprobante": "El comprobante supera el máximo permitido (10 MB)."}
                )
            try:
                pos_inicial = self.comprobante.tell() if hasattr(self.comprobante, "tell") else None
                self.comprobante.seek(0)
                cabecera = self.comprobante.read(512)
                if pos_inicial is not None:
                    self.comprobante.seek(pos_inicial)
            except (OSError, ValueError, AttributeError):
                cabecera = b""
            cabecera_lower = (cabecera or b"").lstrip().lower()
            for firma in (b"mz", b"\x7felf", b"<?php", b"#!/", b"<script", b"<svg"):
                if cabecera_lower.startswith(firma) or (
                    firma in {b"<?php", b"<script", b"<svg"} and firma in cabecera_lower
                ):
                    raise ValidationError(
                        {
                            "comprobante": (
                                "El comprobante contiene una firma de archivo no permitida."
                            )
                        }
                    )

    @property
    def codigo(self):
        return f"PAG-{self.pk:04d}" if self.pk else "PAG-BORRADOR"

    @property
    def es_automatico(self):
        return self.metodo in self.METODOS_AUTOMATICOS

    @property
    def es_manual(self):
        return self.metodo in self.METODOS_MANUALES

    def get_absolute_url(self):
        return reverse(
            "pagos:recibo",
            kwargs={"pk": self.pk, "token": self.token},
        )

    def __str__(self):
        return f"{self.codigo} · {self.presupuesto.folio} · ${self.monto_usd} USD ({self.get_estado_display()})"

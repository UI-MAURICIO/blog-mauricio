from decimal import Decimal, ROUND_HALF_UP

from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse

from aplicaciones.catalogo.models import ContenidoPublicable


class Servicio(ContenidoPublicable):
    class ModeloCobro(models.TextChoices):
        UNICO = "unico", "Proyecto único"
        MENSUAL = "mensual", "Plan mensual"
        HORA = "hora", "Por jornada / hora"

    modalidad = models.CharField(
        max_length=20,
        choices=[
            ("remoto", "Remoto"),
            ("presencial", "Presencial"),
            ("hibrido", "Híbrido"),
        ],
        default="remoto",
    )
    precio_desde = models.DecimalField(
        "precio base (USD)",
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
    )
    costo_mano_obra = models.DecimalField(
        "mano de obra estimada (USD)",
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    modelo_cobro = models.CharField(
        "modelo de cobro",
        max_length=16,
        choices=ModeloCobro.choices,
        default=ModeloCobro.UNICO,
    )

    class Meta(ContenidoPublicable.Meta):
        verbose_name = "servicio"
        verbose_name_plural = "servicios"
        indexes = [
            models.Index(
                fields=["estado", "fecha_publicacion"],
                name="servicio_estado_fecha",
            ),
        ]

    def clean(self):
        super().clean()
        errores = {}
        if self.precio_desde is not None and self.precio_desde < 0:
            errores["precio_desde"] = "El precio base no puede ser negativo."
        if self.costo_mano_obra is not None and self.costo_mano_obra < 0:
            errores["costo_mano_obra"] = "La mano de obra estimada no puede ser negativa."
        if errores:
            raise ValidationError(errores)

    @property
    def precio_usd(self):
        return self.precio_desde if self.precio_desde is not None else Decimal("0.00")

    @property
    def mano_obra_usd(self):
        if self.costo_mano_obra and self.costo_mano_obra > 0:
            return self.costo_mano_obra
        if self.precio_desde and self.precio_desde > 0:
            return (self.precio_desde * Decimal("0.40")).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        return Decimal("0.00")

    def get_absolute_url(self):
        return reverse("servicios:detalle", kwargs={"slug": self.slug})

from django.db import models
from django.urls import reverse

from aplicaciones.catalogo.models import ContenidoPublicable


class Publicacion(ContenidoPublicable):
    class Tipo(models.TextChoices):
        ARTICULO = "articulo", "Artículo"
        REVISTA = "revista", "Revista"

    tipo = models.CharField(max_length=12, choices=Tipo.choices, default=Tipo.ARTICULO)
    numero = models.CharField(max_length=40, blank=True)
    class Meta(ContenidoPublicable.Meta):
        verbose_name = "publicación"
        verbose_name_plural = "publicaciones"
        indexes = [
            models.Index(
                fields=["estado", "fecha_publicacion"],
                name="publicacion_estado_fecha",
            ),
        ]

    def get_absolute_url(self):
        return reverse("publicaciones:detalle", kwargs={"slug": self.slug})

from django.db import models
from django.urls import reverse

from aplicaciones.catalogo.models import ContenidoPublicable


class Proyecto(ContenidoPublicable):
    enlace = models.URLField("enlace del proyecto", blank=True)
    repositorio = models.URLField("repositorio", blank=True)
    destacado = models.BooleanField(default=False)
    class Meta(ContenidoPublicable.Meta):
        verbose_name = "proyecto"
        verbose_name_plural = "proyectos"
        indexes = [
            models.Index(
                fields=["estado", "fecha_publicacion"],
                name="proyecto_estado_fecha",
            ),
        ]

    def get_absolute_url(self):
        return reverse("proyectos:detalle", kwargs={"slug": self.slug})

from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify


def generar_slug_unico(
    instancia,
    texto,
    campo="slug",
    fallback="elemento",
    reservados=frozenset(),
):
    """Genera un slug único y acotado al max_length del campo destino."""
    max_length = instancia._meta.get_field(campo).max_length
    base = (slugify(texto) or fallback)[:max_length]
    candidato = base
    indice = 2
    queryset = instancia.__class__._default_manager.all()
    if instancia.pk:
        queryset = queryset.exclude(pk=instancia.pk)
    while candidato in reservados or queryset.filter(**{campo: candidato}).exists():
        sufijo = f"-{indice}"
        candidato = f"{base[: max_length - len(sufijo)]}{sufijo}"
        indice += 1
    return candidato


class Categoria(models.Model):
    nombre = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=100, unique=True, blank=True)
    descripcion = models.CharField(max_length=240, blank=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "categoría"
        verbose_name_plural = "categorías"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = generar_slug_unico(self, self.nombre, fallback="categoria")
        super().save(*args, **kwargs)

    def __str__(self):
        return self.nombre


class Etiqueta(models.Model):
    nombre = models.CharField(max_length=60, unique=True)
    slug = models.SlugField(max_length=80, unique=True, blank=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "etiqueta"
        verbose_name_plural = "etiquetas"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = generar_slug_unico(self, self.nombre, fallback="etiqueta")
        super().save(*args, **kwargs)

    def __str__(self):
        return self.nombre


class Recurso(models.Model):
    MAX_BYTES_IMAGEN_DOC = 15 * 1024 * 1024
    MAX_BYTES_AUDIO_VIDEO = 95 * 1024 * 1024
    FIRMAS_PELIGROSAS = (
        b"MZ",
        b"\x7fELF",
        b"<?php",
        b"#!/",
        b"<script",
        b"<svg",
    )

    nombre = models.CharField(max_length=120)
    archivo = models.FileField(
        upload_to="recursos/%Y/%m/",
        validators=[
            FileExtensionValidator(
                allowed_extensions=[
                    "gif",
                    "jpeg",
                    "jpg",
                    "mp3",
                    "mp4",
                    "pdf",
                    "png",
                    "wav",
                    "webm",
                    "webp",
                ]
            )
        ],
    )
    texto_alternativo = models.CharField(max_length=180, blank=True)
    publicado = models.BooleanField(default=True, db_index=True)
    destacado = models.BooleanField(default=False)
    orden = models.PositiveSmallIntegerField(default=0)
    subido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recursos_subidos",
    )
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado"]
        verbose_name = "recurso multimedia"
        verbose_name_plural = "recursos multimedia"

    def clean(self):
        super().clean()
        if not self.archivo:
            return
        try:
            tamano = self.archivo.size
        except (OSError, ValueError):
            return
        nombre = (self.archivo.name or "").lower()
        es_audiovisual = nombre.endswith((".mp4", ".webm", ".mp3", ".wav"))
        limite = (
            self.MAX_BYTES_AUDIO_VIDEO
            if es_audiovisual
            else self.MAX_BYTES_IMAGEN_DOC
        )
        if tamano > limite:
            limite_mb = limite // (1024 * 1024)
            raise ValidationError(
                {
                    "archivo": (
                        f"El archivo supera el tamaño máximo permitido "
                        f"({limite_mb} MB)."
                    )
                }
            )
        try:
            pos_inicial = self.archivo.tell() if hasattr(self.archivo, "tell") else None
            self.archivo.seek(0)
            cabecera = self.archivo.read(512)
            if pos_inicial is not None:
                self.archivo.seek(pos_inicial)
        except (OSError, ValueError, AttributeError):
            cabecera = b""
        cabecera_lower = (cabecera or b"").lstrip().lower()
        for firma in self.FIRMAS_PELIGROSAS:
            if cabecera_lower.startswith(firma.lower()) or (
                firma in {b"<?php", b"<script", b"<svg"} and firma in cabecera_lower
            ):
                raise ValidationError(
                    {
                        "archivo": (
                            "El contenido del archivo no corresponde a un formato multimedia seguro."
                        )
                    }
                )

    def __str__(self):
        return self.nombre


class Producto(models.Model):
    SLUGS_RESERVADOS = frozenset({"galeria", "agente"})
    class Estilo(models.TextChoices):
        PACKAGING = "packaging", "Packaging"
        SYSTEMS = "systems", "Sistema empresarial"
        LABEL = "label", "Etiqueta"
        DIGITAL = "digital", "Experiencia digital"

    class ModeloCobro(models.TextChoices):
        UNICO = "unico", "Proyecto único"
        MENSUAL = "mensual", "Suscripción mensual"
        HITO = "hito", "Por hitos"

    nombre = models.CharField(max_length=140)
    slug = models.SlugField(max_length=160, unique=True, blank=True)
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="productos",
    )
    resumen = models.CharField(max_length=240)
    descripcion = models.TextField()
    estilo = models.CharField(
        max_length=16,
        choices=Estilo.choices,
        default=Estilo.PACKAGING,
    )
    imagen = models.ForeignKey(
        Recurso,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="productos",
    )
    galeria = models.ManyToManyField(
        Recurso,
        blank=True,
        related_name="productos_galeria",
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
    destacado = models.BooleanField(default=False)
    activo = models.BooleanField(default=True, db_index=True)
    orden = models.PositiveSmallIntegerField(default=0)
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["orden", "nombre"]
        indexes = [
            models.Index(
                fields=["activo", "destacado", "orden"],
                name="producto_act_dest_orden",
            ),
            models.Index(
                fields=["activo", "categoria", "orden"],
                name="producto_act_cat_orden",
            ),
        ]
        verbose_name = "producto o solución"
        verbose_name_plural = "productos y soluciones"

    def clean(self):
        super().clean()
        errores = {}
        if self.slug and self.slug in self.SLUGS_RESERVADOS:
            errores["slug"] = "Este slug está reservado por una ruta del catálogo."
        if self.precio_desde is not None and self.precio_desde < 0:
            errores["precio_desde"] = "El precio base no puede ser negativo."
        if self.costo_mano_obra is not None and self.costo_mano_obra < 0:
            errores["costo_mano_obra"] = "La mano de obra estimada no puede ser negativa."
        if errores:
            raise ValidationError(errores)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = generar_slug_unico(
                self,
                self.nombre,
                fallback="producto",
                reservados=self.SLUGS_RESERVADOS,
            )
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("catalogo:detalle", kwargs={"slug": self.slug})

    @property
    def precio_usd(self):
        return self.precio_desde if self.precio_desde is not None else Decimal("0.00")

    @property
    def mano_obra_usd(self):
        if self.costo_mano_obra and self.costo_mano_obra > 0:
            return self.costo_mano_obra
        if self.precio_desde and self.precio_desde > 0:
            return (self.precio_desde * Decimal("0.35")).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        return Decimal("0.00")

    def __str__(self):
        return self.nombre


class EstadoContenido(models.TextChoices):
    BORRADOR = "borrador", "Borrador"
    PUBLICADO = "publicado", "Publicado"
    ARCHIVADO = "archivado", "Archivado"


class ContenidoRecienteManager(models.Manager):
    def publicados(self):
        return self.filter(
            estado=EstadoContenido.PUBLICADO,
            fecha_publicacion__lte=timezone.now(),
        )


class ContenidoPublicable(models.Model):
    objects = ContenidoRecienteManager()
    titulo = models.CharField(max_length=180)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    resumen = models.CharField(max_length=280, blank=True)
    descripcion = models.TextField()
    estado = models.CharField(
        max_length=12,
        choices=EstadoContenido.choices,
        default=EstadoContenido.BORRADOR,
        db_index=True,
    )
    fecha_publicacion = models.DateTimeField(null=True, blank=True, db_index=True)
    categorias = models.ManyToManyField(
        Categoria,
        blank=True,
        related_name="%(app_label)s_%(class)s",
    )
    etiquetas = models.ManyToManyField(
        Etiqueta,
        blank=True,
        related_name="%(app_label)s_%(class)s",
    )
    recursos = models.ManyToManyField(
        Recurso,
        blank=True,
        related_name="%(app_label)s_%(class)s",
    )
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ["-fecha_publicacion", "-creado"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = generar_slug_unico(self, self.titulo, fallback="contenido")
        if self.estado == EstadoContenido.PUBLICADO and not self.fecha_publicacion:
            self.fecha_publicacion = timezone.now()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.titulo

    def get_absolute_url(self):
        raise NotImplementedError("Cada contenido debe definir su URL pública.")

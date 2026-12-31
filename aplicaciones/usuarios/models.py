from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class PerfilUsuario(models.Model):
    """Perfil de rol y canales de contacto para cada cuenta del sistema."""

    class Rol(models.TextChoices):
        SUPERUSUARIO = "superusuario", "Superusuario Root"
        ADMINISTRADOR = "administrador", "Administrador"
        CLIENTE = "cliente", "Cliente"

    class CanalContacto(models.TextChoices):
        CORREO = "correo", "Correo electrónico"
        WHATSAPP = "whatsapp", "WhatsApp"
        RED_SOCIAL = "red_social", "Red social"
        PLATAFORMA = "plataforma", "Mensajería del sitio"

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="perfil",
        verbose_name="usuario",
    )
    rol = models.CharField(
        "rol",
        max_length=20,
        choices=Rol.choices,
        default=Rol.CLIENTE,
        db_index=True,
    )
    empresa = models.CharField("empresa o marca", max_length=120, blank=True)
    telefono_whatsapp = models.CharField("WhatsApp / teléfono", max_length=32, blank=True)
    red_social = models.CharField(
        "red social",
        max_length=160,
        blank=True,
        help_text="Usuario o enlace de Instagram, LinkedIn u otra red.",
    )
    canal_preferido = models.CharField(
        "canal preferido",
        max_length=20,
        choices=CanalContacto.choices,
        default=CanalContacto.CORREO,
    )
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cuentas_legisladas",
        verbose_name="creado por",
    )
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "perfil de usuario"
        verbose_name_plural = "perfiles de usuarios"
        constraints = [
            models.UniqueConstraint(
                fields=["rol"],
                condition=Q(rol="superusuario"),
                name="unico_superusuario_root_perfil",
            ),
        ]

    def clean(self):
        super().clean()
        if (
            self.rol == self.Rol.SUPERUSUARIO
            and PerfilUsuario.objects.filter(rol=self.Rol.SUPERUSUARIO)
            .exclude(pk=self.pk)
            .exists()
        ):
            raise ValidationError(
                {"rol": "Solo puede existir un usuario superusuario root en el sistema."}
            )

    def __str__(self):
        return f"{self.usuario.username} ({self.get_rol_display()})"

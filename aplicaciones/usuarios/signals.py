from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db.backends.signals import connection_created
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from .models import PerfilUsuario


User = get_user_model()


@receiver(connection_created)
def configurar_sqlite_wal(sender, connection, **kwargs):
    """Activa WAL y busy_timeout en SQLite en archivo para reducir bloqueos concurrentes."""
    if connection.vendor != "sqlite":
        return
    db_name = str(connection.settings_dict.get("NAME", ""))
    if not db_name or db_name == ":memory:" or "memorydb" in db_name:
        return
    with connection.cursor() as cursor:
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA synchronous=NORMAL;")
        cursor.execute("PRAGMA busy_timeout=20000;")


def _rol_para_usuario(user):
    if user.is_superuser:
        return PerfilUsuario.Rol.SUPERUSUARIO
    if user.is_staff:
        return PerfilUsuario.Rol.ADMINISTRADOR
    return PerfilUsuario.Rol.CLIENTE


@receiver(pre_save, sender=User)
def garantizar_superusuario_root_unico(sender, instance, **kwargs):
    """Impide registrar o promover un segundo superusuario root en el sistema."""
    if not instance.is_superuser:
        return

    instance.is_staff = True
    existe_otro_root = (
        User.objects.filter(is_superuser=True).exclude(pk=instance.pk).exists()
    )
    if existe_otro_root:
        raise ValidationError(
            "Solo puede existir un usuario superusuario root en el sistema."
        )


@receiver(post_save, sender=User)
def sincronizar_perfil_usuario(sender, instance, **kwargs):
    """Crea o sincroniza el PerfilUsuario con el rol efectivo de la cuenta."""
    if kwargs.get("raw", False):
        return
    rol_esperado = _rol_para_usuario(instance)
    perfil, creado = PerfilUsuario.objects.get_or_create(
        usuario=instance,
        defaults={"rol": rol_esperado},
    )
    if not creado and perfil.rol != rol_esperado:
        perfil.rol = rol_esperado
        perfil.save(update_fields=["rol", "actualizado"])

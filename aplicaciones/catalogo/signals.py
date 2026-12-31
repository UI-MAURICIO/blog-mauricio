from django.db import transaction
from django.core.cache import cache
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from .models import Categoria, Producto, Recurso


def invalidar_menu_catalogo():
    cache.delete("menu-catalogo-v1")


@receiver(post_save, sender=Categoria)
@receiver(post_delete, sender=Categoria)
@receiver(post_save, sender=Producto)
@receiver(post_delete, sender=Producto)
def invalidar_cache_catalogo(sender, instance, **kwargs):
    invalidar_menu_catalogo()


def _programar_eliminacion_si_huerfano(sender, almacenamiento, nombre_archivo):
    if not nombre_archivo:
        return

    def eliminar_si_no_se_reutiliza():
        if not sender.objects.filter(archivo=nombre_archivo).exists():
            almacenamiento.delete(nombre_archivo)

    transaction.on_commit(eliminar_si_no_se_reutiliza)


@receiver(pre_save, sender=Recurso)
def eliminar_archivo_reemplazado_recurso(sender, instance, **kwargs):
    if not instance.pk:
        return
    anterior = (
        sender.objects.filter(pk=instance.pk)
        .values_list("archivo", flat=True)
        .first()
    )
    nuevo = instance.archivo.name if instance.archivo else ""
    if anterior and anterior != nuevo:
        _programar_eliminacion_si_huerfano(
            sender,
            instance.archivo.storage,
            anterior,
        )


@receiver(post_delete, sender=Recurso)
def eliminar_archivo_recurso_sin_referencias(sender, instance, **kwargs):
    if not instance.archivo:
        return
    _programar_eliminacion_si_huerfano(
        sender,
        instance.archivo.storage,
        instance.archivo.name,
    )

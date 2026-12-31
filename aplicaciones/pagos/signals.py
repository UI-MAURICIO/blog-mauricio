from django.db import transaction
from django.db.models.signals import post_delete, pre_save
from django.dispatch import receiver

from .models import Pago


def _programar_eliminacion_comprobante_huerfano(sender, almacenamiento, nombre_archivo):
    if not nombre_archivo:
        return

    def eliminar_si_no_se_reutiliza():
        if not sender.objects.filter(comprobante=nombre_archivo).exists():
            almacenamiento.delete(nombre_archivo)

    transaction.on_commit(eliminar_si_no_se_reutiliza)


@receiver(pre_save, sender=Pago)
def eliminar_comprobante_reemplazado(sender, instance, **kwargs):
    if not instance.pk:
        return
    anterior = (
        sender.objects.filter(pk=instance.pk)
        .values_list("comprobante", flat=True)
        .first()
    )
    nuevo = instance.comprobante.name if instance.comprobante else ""
    if anterior and anterior != nuevo:
        _programar_eliminacion_comprobante_huerfano(
            sender,
            instance.comprobante.storage,
            anterior,
        )


@receiver(post_delete, sender=Pago)
def eliminar_comprobante_al_borrar_pago(sender, instance, **kwargs):
    if not instance.comprobante:
        return
    _programar_eliminacion_comprobante_huerfano(
        sender,
        instance.comprobante.storage,
        instance.comprobante.name,
    )

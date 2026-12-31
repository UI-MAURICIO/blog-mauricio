from django.conf import settings
from django.db import migrations


def poblar_perfiles_y_grupos(apps, schema_editor):
    app_label, model_name = settings.AUTH_USER_MODEL.split(".")
    User = apps.get_model(app_label, model_name)
    PerfilUsuario = apps.get_model("usuarios", "PerfilUsuario")
    Group = apps.get_model("auth", "Group")

    Group.objects.get_or_create(name="Administradores")

    for usuario in User.objects.all():
        if usuario.is_superuser:
            rol = "superusuario"
        elif usuario.is_staff:
            rol = "administrador"
        else:
            rol = "cliente"
        PerfilUsuario.objects.get_or_create(
            usuario=usuario,
            defaults={"rol": rol},
        )


def revertir_perfiles_y_grupos(apps, schema_editor):
    PerfilUsuario = apps.get_model("usuarios", "PerfilUsuario")
    PerfilUsuario.objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [
        ("usuarios", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(poblar_perfiles_y_grupos, revertir_perfiles_y_grupos),
    ]

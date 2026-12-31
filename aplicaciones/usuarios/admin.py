from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import PerfilUsuario


User = get_user_model()


class PerfilUsuarioInline(admin.StackedInline):
    model = PerfilUsuario
    fk_name = "usuario"
    can_delete = False
    extra = 0
    readonly_fields = ("rol", "creado_por", "creado", "actualizado")
    fields = (
        "rol",
        "empresa",
        "telefono_whatsapp",
        "red_social",
        "canal_preferido",
        "creado_por",
        "creado",
        "actualizado",
    )


class UsuarioAdmin(BaseUserAdmin):
    inlines = (PerfilUsuarioInline,)
    list_display = (
        "username",
        "email",
        "first_name",
        "last_name",
        "rol_sistema",
        "is_active",
    )
    list_filter = ("is_superuser", "is_staff", "is_active", "groups")

    @admin.display(description="Rol del sistema")
    def rol_sistema(self, obj):
        if obj.is_superuser:
            return PerfilUsuario.Rol.SUPERUSUARIO.label
        if obj.is_staff:
            return PerfilUsuario.Rol.ADMINISTRADOR.label
        return PerfilUsuario.Rol.CLIENTE.label

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        if "is_superuser" in form.base_fields:
            existe_otro_root = (
                User.objects.filter(is_superuser=True)
                .exclude(pk=getattr(obj, "pk", None))
                .exists()
            )
            if existe_otro_root:
                form.base_fields["is_superuser"].disabled = True
                form.base_fields["is_superuser"].help_text = (
                    "Bloqueado: solo puede existir un usuario superusuario root en el sistema."
                )
        return form

    def has_change_permission(self, request, obj=None):
        if obj is not None and obj.is_superuser and not request.user.is_superuser:
            return False
        return super().has_change_permission(request, obj)

    def get_readonly_fields(self, request, obj=None):
        readonly = list(super().get_readonly_fields(request, obj))
        if not request.user.is_superuser:
            for field in ("is_superuser", "is_staff", "groups", "user_permissions"):
                if field not in readonly:
                    readonly.append(field)
        return tuple(readonly)

    def has_delete_permission(self, request, obj=None):
        if obj is not None and obj.is_superuser:
            return False
        return super().has_delete_permission(request, obj)


try:
    admin.site.unregister(User)
except admin.sites.NotRegistered:
    pass
admin.site.register(User, UsuarioAdmin)

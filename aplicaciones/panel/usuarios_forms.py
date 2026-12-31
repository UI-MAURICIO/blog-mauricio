from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import SetPasswordForm, UserCreationForm
from django.contrib.auth.models import Group, Permission


from aplicaciones.usuarios.models import PerfilUsuario


User = get_user_model()


class _PerfilUsuarioFormMixin:
    def _agregar_campos_perfil(self):
        self.fields["empresa"] = forms.CharField(
            label="Empresa o marca",
            max_length=120,
            required=False,
        )
        self.fields["telefono_whatsapp"] = forms.CharField(
            label="WhatsApp / teléfono",
            max_length=32,
            required=False,
        )
        self.fields["red_social"] = forms.CharField(
            label="Red social",
            max_length=160,
            required=False,
        )
        self.fields["canal_preferido"] = forms.ChoiceField(
            label="Canal preferido",
            choices=PerfilUsuario.CanalContacto.choices,
            required=False,
            initial=PerfilUsuario.CanalContacto.CORREO,
        )
        if getattr(self, "instance", None) and self.instance.pk:
            perfil = getattr(self.instance, "perfil", None)
            if perfil:
                self.fields["empresa"].initial = perfil.empresa
                self.fields["telefono_whatsapp"].initial = perfil.telefono_whatsapp
                self.fields["red_social"].initial = perfil.red_social
                self.fields["canal_preferido"].initial = perfil.canal_preferido

    def _guardar_perfil(self, user, creado_por=None):
        perfil, _ = PerfilUsuario.objects.get_or_create(usuario=user)
        perfil.rol = (
            PerfilUsuario.Rol.SUPERUSUARIO
            if user.is_superuser
            else PerfilUsuario.Rol.ADMINISTRADOR
            if user.is_staff
            else PerfilUsuario.Rol.CLIENTE
        )
        perfil.empresa = self.cleaned_data.get("empresa", "").strip()
        perfil.telefono_whatsapp = self.cleaned_data.get("telefono_whatsapp", "").strip()
        perfil.red_social = self.cleaned_data.get("red_social", "").strip()
        canal = self.cleaned_data.get("canal_preferido") or PerfilUsuario.CanalContacto.CORREO
        perfil.canal_preferido = canal
        if creado_por and perfil.creado_por_id is None:
            perfil.creado_por = creado_por
        perfil.save()
        return perfil


class PanelUserCreationForm(_PerfilUsuarioFormMixin, UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = (
            "username",
            "first_name",
            "last_name",
            "email",
            "is_active",
            "is_staff",
            "groups",
            "user_permissions",
        )
        labels = {
            "username": "Nombre de usuario",
            "first_name": "Nombre",
            "last_name": "Apellido",
            "email": "Correo electrónico",
            "is_active": "Cuenta activa",
            "is_staff": "Rol Administrador (acceso al Panel y Django Admin según permisos)",
            "groups": "Grupos",
            "user_permissions": "Permisos directos",
        }
        widgets = {
            "groups": forms.SelectMultiple(attrs={"size": 8}),
            "user_permissions": forms.SelectMultiple(attrs={"size": 12}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._agregar_campos_perfil()
        self.fields["is_active"].initial = True
        self.fields["is_staff"].help_text = (
            "Activa esta opción para legislar una cuenta con rol Administrador. "
            "Si queda desmarcada, la cuenta tendrá rol Cliente."
        )
        self.fields["password1"].label = "Contraseña"
        self.fields["password2"].label = "Confirmar contraseña"
        self.fields["password1"].help_text = (
            "Usa una contraseña única que cumpla las validaciones del sitio."
        )
        self.order_fields(
            (
                "username",
                "first_name",
                "last_name",
                "email",
                "empresa",
                "telefono_whatsapp",
                "red_social",
                "canal_preferido",
                "password1",
                "password2",
                "is_active",
                "is_staff",
                "groups",
                "user_permissions",
            )
        )
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "panel-form-control")

    def save(self, commit=True, creado_por=None):
        user = super().save(commit=commit)
        if commit:
            self._guardar_perfil(user, creado_por=creado_por)
        return user


class PanelUserUpdateForm(_PerfilUsuarioFormMixin, forms.ModelForm):
    class Meta:
        model = User
        fields = (
            "username",
            "first_name",
            "last_name",
            "email",
            "is_active",
            "is_staff",
            "groups",
            "user_permissions",
        )
        labels = PanelUserCreationForm.Meta.labels
        widgets = PanelUserCreationForm.Meta.widgets

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._agregar_campos_perfil()
        self.fields["is_staff"].help_text = (
            "Activa para rol Administrador; desmarca para rol Cliente."
        )
        self.order_fields(
            (
                "username",
                "first_name",
                "last_name",
                "email",
                "empresa",
                "telefono_whatsapp",
                "red_social",
                "canal_preferido",
                "is_active",
                "is_staff",
                "groups",
                "user_permissions",
            )
        )
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "panel-form-control")

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            self._guardar_perfil(user)
        return user


class PanelGroupForm(forms.ModelForm):
    class Meta:
        model = Group
        fields = ("name", "permissions")
        labels = {"name": "Nombre del grupo", "permissions": "Permisos"}
        widgets = {"permissions": forms.SelectMultiple(attrs={"size": 16})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["permissions"].queryset = Permission.objects.select_related(
            "content_type"
        ).order_by("content_type__app_label", "content_type__model", "codename")
        self.fields["permissions"].help_text = (
            "Asigna solo los permisos necesarios para las tareas del grupo."
        )
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "panel-form-control")


class PanelSetPasswordForm(SetPasswordForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["new_password1"].label = "Nueva contraseña"
        self.fields["new_password2"].label = "Confirmar contraseña"
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "panel-form-control")

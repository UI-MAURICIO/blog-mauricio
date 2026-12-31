from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .models import PerfilUsuario


User = get_user_model()


class RegistroClienteForm(UserCreationForm):
    first_name = forms.CharField(label="Nombre", max_length=150, required=True)
    last_name = forms.CharField(label="Apellido", max_length=150, required=False)
    email = forms.EmailField(label="Correo electrónico", required=True)
    empresa = forms.CharField(label="Empresa o marca (opcional)", max_length=120, required=False)
    telefono_whatsapp = forms.CharField(
        label="WhatsApp / teléfono (opcional)",
        max_length=32,
        required=False,
    )
    red_social = forms.CharField(
        label="Red social (Instagram, LinkedIn, etc.)",
        max_length=160,
        required=False,
    )
    canal_preferido = forms.ChoiceField(
        label="Canal de contacto preferido",
        choices=PerfilUsuario.CanalContacto.choices,
        initial=PerfilUsuario.CanalContacto.CORREO,
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = (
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
        )
        labels = {
            "username": "Nombre de usuario",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password1"].label = "Contraseña"
        self.fields["password2"].label = "Confirmar contraseña"
        placeholders = {
            "username": "ej. ana.perez",
            "first_name": "Tu nombre",
            "last_name": "Tu apellido",
            "email": "correo@empresa.com",
            "empresa": "Nombre de tu negocio o marca",
            "telefono_whatsapp": "+58 412 000 0000",
            "red_social": "@usuario o enlace",
            "password1": "Mínimo 8 caracteres",
            "password2": "Repite tu contraseña",
        }
        for name, field in self.fields.items():
            field.widget.attrs.setdefault("class", "panel-login-input")
            if name in placeholders:
                field.widget.attrs.setdefault("placeholder", placeholders[name])

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Ya existe una cuenta registrada con este correo.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"].strip().lower()
        user.first_name = self.cleaned_data["first_name"].strip()
        user.last_name = self.cleaned_data.get("last_name", "").strip()
        user.is_staff = False
        user.is_superuser = False
        user.is_active = True
        if commit:
            user.save()
            perfil, _ = PerfilUsuario.objects.get_or_create(usuario=user)
            perfil.rol = PerfilUsuario.Rol.CLIENTE
            perfil.empresa = self.cleaned_data.get("empresa", "").strip()
            perfil.telefono_whatsapp = self.cleaned_data.get("telefono_whatsapp", "").strip()
            perfil.red_social = self.cleaned_data.get("red_social", "").strip()
            perfil.canal_preferido = self.cleaned_data["canal_preferido"]
            perfil.save()
        return user


class LoginClienteForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Usuario"
        self.fields["username"].widget.attrs.update(
            {
                "class": "panel-login-input",
                "autocomplete": "username",
                "autocapitalize": "none",
                "spellcheck": "false",
                "placeholder": "Tu nombre de usuario",
            }
        )
        self.fields["password"].label = "Contraseña"
        self.fields["password"].widget.attrs.update(
            {
                "class": "panel-login-input",
                "autocomplete": "current-password",
                "placeholder": "Tu contraseña",
            }
        )


class PerfilClienteForm(forms.ModelForm):
    first_name = forms.CharField(label="Nombre", max_length=150, required=True)
    last_name = forms.CharField(label="Apellido", max_length=150, required=False)
    email = forms.EmailField(label="Correo electrónico", required=True)

    class Meta:
        model = PerfilUsuario
        fields = ("empresa", "telefono_whatsapp", "red_social", "canal_preferido")

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        if user is not None:
            self.fields["first_name"].initial = user.first_name
            self.fields["last_name"].initial = user.last_name
            self.fields["email"].initial = user.email
        self.order_fields(
            (
                "first_name",
                "last_name",
                "email",
                "empresa",
                "telefono_whatsapp",
                "red_social",
                "canal_preferido",
            )
        )
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "panel-login-input")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if (
            self.user is not None
            and User.objects.filter(email__iexact=email).exclude(pk=self.user.pk).exists()
        ):
            raise forms.ValidationError("Este correo ya está siendo usado por otra cuenta.")
        return email

    def save(self, commit=True):
        perfil = super().save(commit=False)
        if commit and self.user is not None:
            self.user.first_name = self.cleaned_data["first_name"].strip()
            self.user.last_name = self.cleaned_data.get("last_name", "").strip()
            self.user.email = self.cleaned_data["email"].strip().lower()
            self.user.save(update_fields=["first_name", "last_name", "email"])
            perfil.save()
        return perfil

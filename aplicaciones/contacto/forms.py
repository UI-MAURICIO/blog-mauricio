from django import forms

from aplicaciones.catalogo.models import Producto

from .models import ConfiguracionRedes, MensajeContacto, Presupuesto, RespuestaMensaje


class ContactoForm(forms.ModelForm):
    sitio_web = forms.CharField(
        required=False,
        label="",
        widget=forms.TextInput(
            attrs={
                "tabindex": "-1",
                "autocomplete": "off",
                "class": "honeypot",
                "aria-hidden": "true",
            }
        ),
    )
    producto = forms.ModelChoiceField(
        label="Solución del catálogo (opcional)",
        queryset=Producto.objects.filter(activo=True).order_by("orden", "nombre"),
        required=False,
        empty_label="Consulta general / a medida",
    )
    canal_preferido = forms.ChoiceField(
        label="Canal de respuesta preferido",
        choices=MensajeContacto.CanalPreferido.choices,
        required=False,
        initial=MensajeContacto.CanalPreferido.PLATAFORMA,
    )
    modelo_negocio = forms.ChoiceField(
        label="Modelo de negocio y forma de trabajo",
        choices=Presupuesto.ModeloNegocio.choices,
        required=False,
        initial=Presupuesto.ModeloNegocio.LLAVE_EN_MANO,
    )
    empresa_negocio = forms.CharField(
        label="Empresa, marca o emprendimiento",
        max_length=140,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Ej. Café Andino, Distribuidora Norte..."}),
    )
    sector_industria = forms.CharField(
        label="Sector o giro comercial",
        max_length=120,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Ej. Alimentos, retail, tecnología, salud..."}),
    )
    objetivo_principal = forms.CharField(
        label="¿Qué objetivo comercial quieres lograr?",
        max_length=240,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Ej. Lanzar nueva línea de empaques, vender online, controlar inventario..."}),
    )
    contenido_requerido = forms.MultipleChoiceField(
        label="Contenido y módulos que realmente necesitas",
        choices=Presupuesto.CONTENIDO_OPCIONES,
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    estado_material = forms.ChoiceField(
        label="¿Con qué material cuentas hoy?",
        choices=Presupuesto.EstadoMaterial.choices,
        required=False,
        initial=Presupuesto.EstadoMaterial.PARCIAL,
    )
    complejidad = forms.ChoiceField(
        label="Nivel de complejidad técnica / alcance",
        choices=Presupuesto.Complejidad.choices,
        required=False,
        initial=Presupuesto.Complejidad.ESTANDAR,
    )
    urgencia = forms.ChoiceField(
        label="Plazo deseado de entrega",
        choices=Presupuesto.Urgencia.choices,
        required=False,
        initial=Presupuesto.Urgencia.NORMAL,
    )
    referencias_visuales = forms.CharField(
        label="Referencias, enlaces o redes que te gustan (opcional)",
        max_length=1500,
        required=False,
        widget=forms.Textarea(
            attrs={
                "rows": 2,
                "placeholder": "Pega enlaces de inspiración, tu sitio actual o cuentas de Instagram/Web.",
            }
        ),
    )
    seleccion_json = forms.CharField(
        required=False,
        widget=forms.HiddenInput(attrs={"data-budget-selection-input": ""}),
    )
    modo_presupuesto = forms.CharField(
        required=False,
        widget=forms.HiddenInput(),
    )

    class Meta:
        model = MensajeContacto
        fields = (
            "nombre",
            "correo",
            "telefono_whatsapp",
            "red_social",
            "canal_preferido",
            "producto",
            "asunto",
            "mensaje",
        )
        widgets = {
            "asunto": forms.TextInput(
                attrs={"placeholder": "Ej. Presupuesto de packaging + tienda conectada"}
            ),
            "mensaje": forms.Textarea(
                attrs={
                    "rows": 4,
                    "placeholder": "Cuéntanos detalles clave del contenido, funcionalidades, cantidades o cualquier requerimiento especial.",
                }
            ),
        }

    def clean_canal_preferido(self):
        return (
            self.cleaned_data.get("canal_preferido")
            or MensajeContacto.CanalPreferido.PLATAFORMA
        )

    def clean_sitio_web(self):
        sitio_web = self.cleaned_data["sitio_web"]
        if sitio_web:
            raise forms.ValidationError("No se pudo enviar el mensaje.")
        return sitio_web


class NuevaConsultaClienteForm(forms.ModelForm):
    producto = forms.ModelChoiceField(
        label="Solución del catálogo (opcional)",
        queryset=Producto.objects.filter(activo=True).order_by("orden", "nombre"),
        required=False,
        empty_label="Consulta general / a medida",
    )

    class Meta:
        model = MensajeContacto
        fields = (
            "producto",
            "canal_preferido",
            "telefono_whatsapp",
            "red_social",
            "asunto",
            "mensaje",
        )
        widgets = {
            "mensaje": forms.Textarea(
                attrs={
                    "rows": 5,
                    "placeholder": "Cuéntanos tu duda sobre el catálogo, alcance, cantidades o características.",
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "panel-login-input")


class RespuestaMensajeForm(forms.ModelForm):
    enviar_correo = forms.BooleanField(
        label="Enviar copia por correo electrónico al cliente",
        required=False,
        initial=True,
    )

    class Meta:
        model = RespuestaMensaje
        fields = ("canal_entrega", "cuerpo")
        labels = {
            "canal_entrega": "Canal de seguimiento",
            "cuerpo": "Escribe tu respuesta",
        }
        widgets = {
            "cuerpo": forms.Textarea(
                attrs={
                    "rows": 4,
                    "placeholder": "Escribe una respuesta clara para continuar la conversación...",
                }
            ),
        }

    def __init__(self, *args, es_equipo=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.es_equipo = es_equipo
        if not es_equipo:
            self.fields.pop("enviar_correo", None)
            self.fields.pop("canal_entrega", None)
        else:
            for field_name in ("canal_entrega", "cuerpo"):
                self.fields[field_name].widget.attrs.setdefault(
                    "class", "panel-form-control"
                )


class ConfiguracionRedesForm(forms.ModelForm):
    class Meta:
        model = ConfiguracionRedes
        fields = (
            "whatsapp_numero",
            "whatsapp_mensaje",
            "instagram",
            "telegram",
            "facebook",
            "tiktok",
            "linkedin",
            "youtube",
            "x_twitter",
            "correo_publico",
        )
        widgets = {
            "whatsapp_numero": forms.TextInput(attrs={"placeholder": "584241337866"}),
            "whatsapp_mensaje": forms.TextInput(
                attrs={"placeholder": "Hola, quiero información sobre sus servicios."}
            ),
            "instagram": forms.TextInput(attrs={"placeholder": "@impulsodigital o https://instagram.com/..."}),
            "telegram": forms.TextInput(attrs={"placeholder": "@impulsodigital o https://t.me/..."}),
            "facebook": forms.TextInput(attrs={"placeholder": "impulsodigital o https://facebook.com/..."}),
            "tiktok": forms.TextInput(attrs={"placeholder": "@impulsodigital o https://tiktok.com/@..."}),
            "linkedin": forms.TextInput(attrs={"placeholder": "https://linkedin.com/in/..."}),
            "youtube": forms.TextInput(attrs={"placeholder": "@impulsodigital o https://youtube.com/..."}),
            "x_twitter": forms.TextInput(attrs={"placeholder": "@impulsodigital o https://x.com/..."}),
            "correo_publico": forms.EmailInput(attrs={"placeholder": "contacto@impulsodigital.com.de"}),
        }

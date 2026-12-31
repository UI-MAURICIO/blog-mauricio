from django import forms

from .models import ConfiguracionPago, Pago


class CheckoutHibridoForm(forms.Form):
    modalidad = forms.ChoiceField(
        label="¿Cuánto deseas pagar ahora?",
        choices=(
            (Pago.Modalidad.ANTICIPO, "Anticipo sugerido"),
            (Pago.Modalidad.TOTAL, "Pago total (100%)"),
        ),
        initial=Pago.Modalidad.ANTICIPO,
    )
    metodo = forms.ChoiceField(
        label="Método de pago",
        choices=Pago.Metodo.choices,
    )
    referencia_externa = forms.CharField(
        label="Número de referencia o confirmación",
        max_length=180,
        required=False,
        widget=forms.TextInput(
            attrs={
                "placeholder": "Ej. 004829104 / ID de operación Zelle o Binance",
                "autocomplete": "off",
            }
        ),
    )
    titular_origen = forms.CharField(
        label="Titular, correo o teléfono desde donde pagaste",
        max_length=140,
        required=False,
        widget=forms.TextInput(
            attrs={"placeholder": "Ej. María Pérez · 0414-0000000 / correo@dominio.com"}
        ),
    )
    comprobante = forms.FileField(
        label="Adjuntar capture o comprobante (JPG, PNG, WEBP o PDF · máx. 10 MB)",
        required=False,
        widget=forms.ClearableFileInput(
            attrs={"accept": ".jpg,.jpeg,.png,.webp,.pdf"}
        ),
    )
    notas_cliente = forms.CharField(
        label="Nota adicional (opcional)",
        max_length=1500,
        required=False,
        widget=forms.Textarea(
            attrs={
                "rows": 2,
                "placeholder": "Horario del pago, banco emisor o detalle útil para la verificación.",
            }
        ),
    )

    def __init__(self, *args, metodos_permitidos=None, tiene_anticipo_cubierto=False, **kwargs):
        super().__init__(*args, **kwargs)
        if metodos_permitidos:
            etiquetas = dict(Pago.Metodo.choices)
            self.fields["metodo"].choices = [
                (clave, etiquetas[clave])
                for clave in metodos_permitidos
                if clave in etiquetas
            ]
        if tiene_anticipo_cubierto:
            self.fields["modalidad"].choices = [
                (Pago.Modalidad.SALDO, "Liquidar saldo pendiente (100%)"),
            ]
            self.fields["modalidad"].initial = Pago.Modalidad.SALDO

    def clean_comprobante(self):
        archivo = self.cleaned_data.get("comprobante")
        if not archivo:
            return archivo
        nombre = (archivo.name or "").lower()
        extensiones = (".jpg", ".jpeg", ".png", ".webp", ".pdf")
        if not nombre.endswith(extensiones):
            raise forms.ValidationError(
                "Formato no permitido. Sube una imagen (JPG, PNG, WEBP) o un PDF."
            )
        if archivo.size > Pago.MAX_BYTES_COMPROBANTE:
            raise forms.ValidationError(
                "El comprobante supera el límite máximo permitido de 10 MB."
            )
        return archivo

    def clean(self):
        cleaned = super().clean()
        metodo = cleaned.get("metodo")
        if metodo in Pago.METODOS_MANUALES:
            referencia = (cleaned.get("referencia_externa") or "").strip()
            titular = (cleaned.get("titular_origen") or "").strip()
            if len(referencia) < 4:
                self.add_error(
                    "referencia_externa",
                    "Indica el número de referencia o confirmación de tu operación (mínimo 4 caracteres).",
                )
            if not titular:
                self.add_error(
                    "titular_origen",
                    "Indica el titular, correo o teléfono desde el cual realizaste el pago.",
                )
        return cleaned


class RevisionPagoForm(forms.Form):
    accion = forms.ChoiceField(
        choices=(
            ("aprobar", "Aprobar y confirmar pago"),
            ("rechazar", "Rechazar comprobante"),
            ("reembolsar", "Marcar como reembolsado"),
        )
    )
    notas_internas = forms.CharField(
        label="Nota de conciliación",
        max_length=1500,
        required=False,
        widget=forms.Textarea(
            attrs={
                "rows": 3,
                "placeholder": "Ej. Verificado en extracto bancario / motivo de rechazo...",
            }
        ),
    )


class ConfiguracionPagoForm(forms.ModelForm):
    class Meta:
        model = ConfiguracionPago
        fields = [
            "stripe_activo",
            "paypal_activo",
            "zelle_activo",
            "binance_activo",
            "pago_movil_activo",
            "transferencia_activo",
            "ubii_activo",
            "modo_sandbox",
            "tasa_cambio_ves",
            "zelle_titular",
            "zelle_correo",
            "binance_id",
            "binance_red",
            "pago_movil_banco",
            "pago_movil_telefono",
            "pago_movil_documento",
            "transferencia_banco",
            "transferencia_cuenta",
            "transferencia_titular",
            "transferencia_documento",
            "ubii_comercio",
            "ubii_identificador",
            "ubii_nota",
            "instrucciones_adicionales",
        ]
        widgets = {
            "instrucciones_adicionales": forms.Textarea(attrs={"rows": 3}),
        }

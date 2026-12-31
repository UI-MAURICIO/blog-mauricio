import base64
import io

from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils.decorators import method_decorator
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.generic import TemplateView
from django_otp import DEVICE_ID_SESSION_KEY, login as otp_login
from django_otp.plugins.otp_totp.models import TOTPDevice
import qrcode
from qrcode.image.svg import SvgPathImage

from aplicaciones.usuarios.permisos import administrador_panel_sin_otp_requerido

from .views import PanelContextMixin


def _generar_qr_svg_data_uri(uri):
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(uri)
    qr.make(fit=True)
    imagen = qr.make_image(image_factory=SvgPathImage)
    buffer = io.BytesIO()
    imagen.save(buffer)
    codificado = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/svg+xml;base64,{codificado}"


@method_decorator(administrador_panel_sin_otp_requerido, name="dispatch")
class PanelSeguridad2FAView(PanelContextMixin, TemplateView):
    """Gestión y enrolamiento de segundo factor (2FA TOTP con QR) para /panel/ y /admin/."""

    template_name = "panel/seguridad/dos_factores.html"

    def _obtener_next_seguro(self, request):
        candidato = (request.POST.get("next") or request.GET.get("next") or "").strip()
        if candidato and url_has_allowed_host_and_scheme(
            candidato,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            return candidato
        return ""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        usuario = self.request.user
        dispositivo_activo = (
            TOTPDevice.objects.filter(user=usuario, confirmed=True).order_by("id").first()
        )
        dispositivo_pendiente = None
        qr_data_uri = ""
        otpauth_uri = ""
        clave_manual = ""

        if not dispositivo_activo:
            dispositivo_pendiente = (
                TOTPDevice.objects.filter(user=usuario, confirmed=False).order_by("-id").first()
            )
            if not dispositivo_pendiente:
                dispositivo_pendiente = TOTPDevice.objects.create(
                    user=usuario,
                    name="Autenticador principal",
                    confirmed=False,
                )
            otpauth_uri = dispositivo_pendiente.config_url
            qr_data_uri = _generar_qr_svg_data_uri(otpauth_uri)
            clave_manual = base64.b32encode(dispositivo_pendiente.bin_key).decode("ascii").rstrip("=")

        context.update(
            {
                "dispositivo_activo": dispositivo_activo,
                "dispositivo_pendiente": dispositivo_pendiente,
                "qr_data_uri": qr_data_uri,
                "otpauth_uri": otpauth_uri,
                "clave_manual": clave_manual,
                "sesion_verificada_otp": bool(
                    getattr(usuario, "is_verified", lambda: False)()
                ),
                "next_url": self._obtener_next_seguro(self.request),
            }
        )
        return context

    def post(self, request):
        accion = request.POST.get("accion", "confirmar")
        usuario = request.user
        codigo = "".join(ch for ch in request.POST.get("codigo", "") if ch.isdigit())
        dispositivo_activo = (
            TOTPDevice.objects.filter(user=usuario, confirmed=True).order_by("id").first()
        )

        if accion == "desactivar":
            if not dispositivo_activo:
                TOTPDevice.objects.filter(user=usuario, confirmed=False).delete()
                messages.info(request, "No había un dispositivo 2FA confirmado activo.")
                return redirect("panel:seguridad_2fa")

            contrasena = request.POST.get("contrasena", "")
            if not contrasena or not usuario.check_password(contrasena):
                messages.error(
                    request,
                    "Debes confirmar tu contraseña actual para desactivar el 2FA.",
                )
                return render(request, self.template_name, self.get_context_data(), status=400)

            if not codigo or not dispositivo_activo.verify_token(codigo):
                messages.error(
                    request,
                    "Debes ingresar un código TOTP válido de 6 dígitos para desactivar el 2FA.",
                )
                return render(request, self.template_name, self.get_context_data(), status=400)

            TOTPDevice.objects.filter(user=usuario).delete()
            request.session.pop(DEVICE_ID_SESSION_KEY, None)
            request.session.cycle_key()
            messages.warning(
                request,
                "2FA desactivado tras verificar tu identidad. Te recomendamos volver a activarlo cuanto antes.",
            )
            return redirect("panel:seguridad_2fa")

        dispositivo = dispositivo_activo or (
            TOTPDevice.objects.filter(user=usuario, confirmed=False).order_by("-id").first()
        )
        if not dispositivo:
            messages.error(request, "No se encontró un dispositivo pendiente. Recarga la página.")
            return redirect("panel:seguridad_2fa")

        if codigo and dispositivo.verify_token(codigo):
            if not dispositivo.confirmed:
                dispositivo.confirmed = True
                dispositivo.save(update_fields=["confirmed"])
                TOTPDevice.objects.filter(user=usuario, confirmed=False).exclude(
                    pk=dispositivo.pk
                ).delete()
            otp_login(request, dispositivo)
            messages.success(
                request,
                "Segundo factor (2FA TOTP) activado y verificado. El acceso a /panel/ y /admin/ ya está blindado.",
            )
            next_url = self._obtener_next_seguro(request)
            if next_url:
                return redirect(next_url)
            return redirect("panel:seguridad_2fa")

        messages.error(
            request,
            "El código de 6 dígitos no es válido o expiró. Intenta con el código actual de tu aplicación.",
        )
        return render(request, self.template_name, self.get_context_data())

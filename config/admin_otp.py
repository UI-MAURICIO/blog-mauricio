"""AdminSite endurecido con verificación de segundo factor (2FA TOTP / django-otp)."""

from django.conf import settings
from django.contrib import admin
from django_otp import user_has_device
from django_otp.admin import OTPAdminSite


class StudioOTPAdminSite(OTPAdminSite):
    site_header = "Impulso Digital"
    site_title = "Administración | Impulso Digital"
    index_title = "Centro de administración"

    def has_permission(self, request):
        base_ok = super(OTPAdminSite, self).has_permission(request)
        if not base_ok:
            return False
        if user_has_device(request.user, confirmed=True):
            return request.user.is_verified()
        if getattr(settings, "OTP_ADMIN_ENFORCE_UNENROLLED", True):
            return request.user.is_verified()
        return True


otp_admin_site = StudioOTPAdminSite(name="admin")


def sincronizar_registro_admin():
    """Replica todos los modelos registrados en admin.site hacia otp_admin_site."""
    admin.autodiscover()
    for modelo, model_admin in list(admin.site._registry.items()):
        if modelo not in otp_admin_site._registry:
            otp_admin_site._registry[modelo] = model_admin.__class__(
                modelo, otp_admin_site
            )
    return otp_admin_site

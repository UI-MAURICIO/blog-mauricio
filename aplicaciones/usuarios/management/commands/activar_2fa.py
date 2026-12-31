from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django_otp.plugins.otp_totp.models import TOTPDevice
import qrcode


class Command(BaseCommand):
    help = "Crea o muestra un dispositivo TOTP (2FA) con código QR en consola para un administrador."

    def add_arguments(self, parser):
        parser.add_argument("username", help="Nombre de usuario (ej. mauricio-a)")
        parser.add_argument(
            "--reiniciar",
            action="store_true",
            help="Elimina dispositivos TOTP previos del usuario antes de generar uno nuevo.",
        )

    def handle(self, *args, **options):
        user_model = get_user_model()
        username = options["username"]
        try:
            usuario = user_model.objects.get(username=username)
        except user_model.DoesNotExist as exc:
            raise CommandError(f"No existe el usuario '{username}'.") from exc

        if options["reiniciar"]:
            TOTPDevice.objects.filter(user=usuario).delete()

        dispositivo = TOTPDevice.objects.filter(user=usuario, confirmed=True).first()
        if not dispositivo:
            dispositivo = TOTPDevice.objects.create(
                user=usuario,
                name="Autenticador CLI",
                confirmed=True,
            )

        uri = dispositivo.config_url
        qr = qrcode.QRCode(border=1)
        qr.add_data(uri)
        qr.make(fit=True)

        self.stdout.write(self.style.SUCCESS(f"2FA TOTP listo para {usuario.username}"))
        self.stdout.write(f"URI otpauth: {uri}\n")
        qr.print_ascii(out=self.stdout, invert=True)

from .base import *


DEBUG = True
# En desarrollo local, si un administrador ya tiene 2FA confirmado se exige siempre el código OTP;
# mientras no lo haya enrolado aún, puede entrar o activarlo desde /panel/seguridad/2fa/.
OTP_ADMIN_ENFORCE_UNENROLLED = False

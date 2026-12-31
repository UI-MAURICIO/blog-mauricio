from django.urls import path

from .views import (
    EspacioClienteView,
    LoginClienteView,
    LogoutClienteView,
    MensajeClienteApiView,
    MensajeClienteCrearView,
    MensajeClienteDetalleView,
    MensajesClienteListaView,
    PerfilClienteView,
    RegistroClienteView,
)


app_name = "usuarios"
urlpatterns = [
    path("", EspacioClienteView.as_view(), name="espacio"),
    path("perfil/", PerfilClienteView.as_view(), name="perfil"),
    path("mensajes/", MensajesClienteListaView.as_view(), name="mensajes"),
    path("mensajes/nuevo/", MensajeClienteCrearView.as_view(), name="mensaje_nuevo"),
    path("mensajes/<int:pk>/", MensajeClienteDetalleView.as_view(), name="mensaje_detalle"),
    path("mensajes/<int:pk>/api/", MensajeClienteApiView.as_view(), name="mensaje_api"),
    path("registro/", RegistroClienteView.as_view(), name="registro"),
    path("iniciar-sesion/", LoginClienteView.as_view(), name="login"),
    path("cerrar-sesion/", LogoutClienteView.as_view(), name="logout"),
]

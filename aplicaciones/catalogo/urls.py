from django.urls import path

from .views import (
    DetalleProductoView,
    ListaProductosView,
    GaleriaView,
    agente_chat,
)


app_name = "catalogo"
urlpatterns = [
    path("", ListaProductosView.as_view(), name="lista"),
    path("galeria/", GaleriaView.as_view(), name="galeria"),
    path("agente/", agente_chat, name="agente_chat"),
    path("<slug:slug>/", DetalleProductoView.as_view(), name="detalle"),
]

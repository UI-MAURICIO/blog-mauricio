from django.urls import path

from .views import DetalleServicioView, ListaServiciosView


app_name = "servicios"
urlpatterns = [
    path("", ListaServiciosView.as_view(), name="lista"),
    path("<slug:slug>/", DetalleServicioView.as_view(), name="detalle"),
]

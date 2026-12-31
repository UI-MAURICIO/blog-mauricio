from django.urls import path

from .views import DetallePublicacionView, ListaPublicacionesView


app_name = "publicaciones"
urlpatterns = [
    path("", ListaPublicacionesView.as_view(), name="lista"),
    path("<slug:slug>/", DetallePublicacionView.as_view(), name="detalle"),
]

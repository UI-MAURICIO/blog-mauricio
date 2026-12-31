from django.urls import path

from .views import DetalleProyectoView, ListaProyectosView


app_name = "proyectos"
urlpatterns = [
    path("", ListaProyectosView.as_view(), name="lista"),
    path("<slug:slug>/", DetalleProyectoView.as_view(), name="detalle"),
]

from django.urls import path

from .views import contacto, presupuesto_detalle


app_name = "contacto"
urlpatterns = [
    path("", contacto, name="formulario"),
    path("presupuesto/<int:pk>/<uuid:token>/", presupuesto_detalle, name="presupuesto_detalle"),
]

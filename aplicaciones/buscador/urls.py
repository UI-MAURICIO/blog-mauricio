from django.urls import path

from .views import buscar


app_name = "buscador"
urlpatterns = [path("", buscar, name="buscar")]

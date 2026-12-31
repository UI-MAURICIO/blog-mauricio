from django.urls import path

from . import views

app_name = "pagos"

urlpatterns = [
    path(
        "checkout/<int:pk>/<uuid:token>/",
        views.checkout_presupuesto,
        name="checkout",
    ),
    path(
        "sandbox/<int:pk>/<uuid:token>/",
        views.sandbox_checkout,
        name="sandbox",
    ),
    path(
        "stripe/retorno/<int:pk>/<uuid:token>/",
        views.stripe_retorno,
        name="stripe_retorno",
    ),
    path(
        "stripe/cancelado/<int:pk>/<uuid:token>/",
        views.stripe_cancelado,
        name="stripe_cancelado",
    ),
    path(
        "stripe/webhook/",
        views.stripe_webhook,
        name="stripe_webhook",
    ),
    path(
        "paypal/retorno/<int:pk>/<uuid:token>/",
        views.paypal_retorno,
        name="paypal_retorno",
    ),
    path(
        "paypal/cancelado/<int:pk>/<uuid:token>/",
        views.paypal_cancelado,
        name="paypal_cancelado",
    ),
    path(
        "recibo/<int:pk>/<uuid:token>/",
        views.recibo_pago,
        name="recibo",
    ),
    path(
        "comprobante/<int:pk>/<uuid:token>/",
        views.comprobante_pago,
        name="comprobante",
    ),
]

from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_protect
from django.urls import reverse
from django.views.generic import DetailView, ListView
import json

from .agente_faq import buscar_respuesta_faq, construir_canales_inmediatos
from .agente_gemini import consultar_agente_gemini, serializar_producto_agente
from .consultas import filtrar_contenidos, filtrar_videos
from .models import Categoria, Etiqueta, Producto, Recurso


class ListaContenidoView(ListView):
    paginate_by = 9

    def get_queryset(self):
        return filtrar_contenidos(
            self.model.objects.publicados().prefetch_related(
                "categorias",
                "etiquetas",
                "recursos",
            ),
            self.request.GET,
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["categorias"] = Categoria.objects.all()
        context["etiquetas"] = Etiqueta.objects.all()
        context["filtros"] = self.request.GET
        context["ordenes"] = (
            ("recientes", "Más recientes"),
            ("antiguos", "Más antiguos"),
            ("titulo", "Título"),
        )
        return context


class DetalleContenidoView(DetailView):
    """Vista base para detalles públicos de contenido editorial publicado."""

    lista_url_name = ""
    seccion = ""
    tipo_contenido = ""

    def get_queryset(self):
        return self.model.objects.publicados().prefetch_related(
            "categorias",
            "etiquetas",
            "recursos",
        )

    def get_tipo_contenido(self):
        return self.tipo_contenido

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["contenido"] = self.object
        context["lista_url"] = reverse(self.lista_url_name)
        context["seccion"] = self.seccion
        context["tipo_contenido"] = self.get_tipo_contenido()
        return context


class ListaProductosView(ListView):
    model = Producto
    template_name = "catalogo/productos.html"
    context_object_name = "productos"
    paginate_by = 12

    def get_queryset(self):
        productos = Producto.objects.filter(activo=True).select_related(
            "categoria",
            "imagen",
        )
        consulta = self.request.GET.get("q", "").strip()[:100]
        categoria = self.request.GET.get("categoria", "").strip()[:100]
        if consulta:
            productos = productos.filter(
                Q(nombre__icontains=consulta)
                | Q(resumen__icontains=consulta)
                | Q(descripcion__icontains=consulta)
            )
        if categoria:
            productos = productos.filter(categoria__slug=categoria)
        return productos

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["categorias"] = Categoria.objects.filter(
            productos__activo=True
        ).distinct()
        context["filtros"] = self.request.GET
        return context


class DetalleProductoView(DetailView):
    model = Producto
    template_name = "catalogo/producto_detalle.html"
    context_object_name = "producto"

    def get_queryset(self):
        return Producto.objects.filter(activo=True).select_related(
            "categoria",
            "imagen",
        ).prefetch_related("galeria")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["migas"] = [
            ("Inicio", reverse("inicio:principal")),
            ("Catálogo", reverse("catalogo:lista")),
        ]
        if self.object.categoria_id:
            context["migas"].append(
                (
                    self.object.categoria.nombre,
                    f"{reverse('catalogo:lista')}?categoria={self.object.categoria.slug}",
                )
            )
        return context


class GaleriaView(ListView):
    template_name = "catalogo/galeria.html"
    context_object_name = "recursos"
    paginate_by = 24

    def get_queryset(self):
        recursos = Recurso.objects.filter(publicado=True).order_by("orden", "-creado")
        tipo = self.request.GET.get("tipo", "").strip()[:20]
        if tipo == "imagenes":
            imagenes = Q()
            for extension in ("gif", "jpeg", "jpg", "png", "webp"):
                imagenes |= Q(archivo__iendswith=f".{extension}")
            recursos = recursos.filter(imagenes)
        elif tipo == "videos":
            recursos = filtrar_videos(recursos)
        elif tipo == "audios":
            recursos = recursos.filter(
                Q(archivo__iendswith=".mp3") | Q(archivo__iendswith=".wav")
            )
        return recursos

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["tipo"] = self.request.GET.get("tipo", "").strip()[:20]
        return context


@require_POST
@csrf_protect
def agente_chat(request):
    try:
        datos = json.loads(request.body or "{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        datos = request.POST
    if not isinstance(datos, dict):
        return JsonResponse(
            {"error": "La solicitud no tiene un formato válido."},
            status=400,
        )

    valor_mensaje = datos.get("mensaje", "")
    if not isinstance(valor_mensaje, str):
        return JsonResponse(
            {"error": "El mensaje debe ser texto."},
            status=400,
        )
    mensaje = valor_mensaje.strip()[:500]
    seleccion = datos.get("seleccion", [])
    if isinstance(seleccion, str):
        try:
            seleccion = json.loads(seleccion)
        except json.JSONDecodeError:
            seleccion = []

    if not mensaje:
        return JsonResponse(
            {"error": "Escribe qué solución estás buscando."},
            status=400,
        )

    from aplicaciones.servicios.models import Servicio

    productos_qs = Producto.objects.filter(activo=True).select_related("categoria")
    catalogo_activo = list(productos_qs[:50])
    servicios_qs = Servicio.objects.publicados()
    servicios_activos = list(servicios_qs[:30])

    seleccion_nombres = [
        nombre
        for item in seleccion
        if isinstance(item, dict)
        and (nombre := str(item.get("name") or "").strip()[:140])
    ] if isinstance(seleccion, list) else []

    resultado_gemini = consultar_agente_gemini(
        mensaje,
        catalogo_activo,
        seleccion_nombres,
        servicios_catalogo=servicios_activos,
    )

    coincidencias = []
    coincidencias_servicios = []
    palabras = [palabra for palabra in mensaje.lower().split() if len(palabra) >= 3][:10]
    if palabras:
        filtro = Q()
        filtro_serv = Q()
        for palabra in palabras:
            filtro |= (
                Q(nombre__icontains=palabra)
                | Q(resumen__icontains=palabra)
                | Q(descripcion__icontains=palabra)
            )
            filtro_serv |= (
                Q(titulo__icontains=palabra)
                | Q(resumen__icontains=palabra)
                | Q(descripcion__icontains=palabra)
            )
        for producto in productos_qs.filter(filtro)[:4]:
            coincidencias.append(serializar_producto_agente(producto))
        for servicio in servicios_qs.filter(filtro_serv)[:3]:
            coincidencias_servicios.append(
                {
                    "nombre": servicio.titulo,
                    "url": servicio.get_absolute_url(),
                    "categoria": f"Servicio · {servicio.get_modalidad_display()}",
                    "precio_usd": f"{servicio.precio_usd:.2f}",
                    "resumen": (servicio.resumen or servicio.descripcion)[:140],
                }
            )

    faq_coincidencia = buscar_respuesta_faq(mensaje)
    if not coincidencias and not coincidencias_servicios and not faq_coincidencia:
        coincidencias = [
            serializar_producto_agente(producto)
            for producto in productos_qs.filter(destacado=True)[:3]
        ]

    canales_inmediatos = construir_canales_inmediatos(mensaje=mensaje)

    if resultado_gemini:
        return JsonResponse({
            "respuesta": resultado_gemini["respuesta"],
            "productos": resultado_gemini["productos"] or coincidencias,
            "servicios": coincidencias_servicios,
            "faq": faq_coincidencia,
            "canales_inmediatos": canales_inmediatos,
            "motor": "gemini",
        })

    if faq_coincidencia:
        respuesta = faq_coincidencia["respuesta"]
    elif seleccion_nombres:
        respuesta = (
            "Ya veo tus ideas seleccionadas: "
            + ", ".join(seleccion_nombres[:5])
            + ". Puedes preguntarme por otra solución o llevarlas al contacto."
        )
    else:
        respuesta = (
            "Estas soluciones pueden encajar con tu necesidad. "
            "Elige una para verla con detalle o añadirla a tu cotización."
        )

    return JsonResponse({
        "respuesta": respuesta,
        "productos": coincidencias,
        "servicios": coincidencias_servicios,
        "faq": faq_coincidencia,
        "canales_inmediatos": canales_inmediatos,
        "motor": "local",
    })

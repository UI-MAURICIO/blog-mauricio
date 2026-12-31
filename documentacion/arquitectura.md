# Arquitectura del portal (IDSMA)

**IDSMA** (*Implementación Digital · Sistemas · Mauricio Arguinzones*) identifica la arquitectura propia del estudio y blog personal: un portal integrado de ingeniería de sistemas, catálogo de soluciones, diseño de packaging y operación empresarial.

El portal separa configuración, contenido, presentación y archivos cargados:

- `config/settings/base.py` contiene configuración compartida; `desarrollo.py`
  y `produccion.py` aplican las opciones por entorno.
- `aplicaciones/catalogo/` centraliza categorías, etiquetas, biblioteca
  multimedia, productos y filtros. Las imágenes de producto reutilizan
  `Recurso`; publicaciones, proyectos y servicios comparten taxonomías.
- `aplicaciones/publicaciones/`, `proyectos/` y `servicios/` contienen sus
  modelos específicos, páginas y registros del panel.
- `aplicaciones/buscador/` reúne búsquedas por texto, tipo, categoría y etiqueta.
- `aplicaciones/contacto/` valida y guarda mensajes con CSRF habilitado.
- `aplicaciones/usuarios/` reserva el punto de extensión local; las cuentas y
  permisos actuales se gestionan con `django.contrib.auth` para no duplicar el
  modelo de usuario.
- `aplicaciones/panel/` ofrece un centro de control privado para superusuarios,
  con navegación lateral contraíble, búsqueda, notificaciones, métricas
  operativas, gráficos calculados desde recuentos reales y actividad reciente.
  `/panel/` conserva el resumen. Las pantallas del panel cubren publicaciones y
  revistas, proyectos, servicios, productos, categorías, etiquetas y recursos
  multimedia; cada vista verifica autenticación y permisos de modelo, usa CSRF
  y presenta confirmación de borrado. Los mensajes de contacto se originan solo
  en el formulario público: el panel permite consultarlos, cambiar su estado y
  eliminarlos, pero no inventar ni editar el contenido recibido.
  `/panel/usuarios/` gestiona cuentas no superusuario, cambios de contraseña,
  grupos y permisos directos mediante los formularios de autenticación de
  Django; `/panel/permisos/` administra grupos y asignaciones, y
  `/panel/permisos/catalogo/` permite consultar los permisos disponibles. Las
  cuentas superusuario se mantienen protegidas y se gestionan desde Django
  Admin. Django Admin permanece intacto y disponible para todos los modelos.
  Las guías están en
  `/panel/documentacion/`; el acceso, en `/panel/iniciar-sesion/`. La interfaz
  compartida se separa en `plantillas/panel/base_panel.html`,
  `recursos/css/panel.css` y `recursos/js/panel.js`; conserva Tailwind ya
  instalado sin añadir un framework desconocido.
- El catálogo de productos se sirve desde `/catalogo/`. Su carrito se conserva
  en `localStorage`, combina productos y servicios en USD y enlaza al cotizador
  formal de `/contacto/` (`Presupuesto`), el cual recalcula precios en servidor
  y conecta con la pasarela híbrida `/pagos/` (Stripe, PayPal, Sandbox y pagos
  directos con comprobantes privados vía `pagos:comprobante`).
- `plantillas/` contiene las vistas HTML compartidas y de cada sección.
- `recursos/` contiene CSS estático. Tailwind se compila con su CLI desde
  `recursos/css/entrada.css` hacia `recursos/css/estilos.css`; `sitio.css`
  conserva los estilos responsive propios y `js/site.js` implementa navegación,
  carrito, lightbox y movimiento progresivo.
- `plantillas/admin/base_site.html` personaliza la marca y la navegación del
  encabezado para todos los módulos de Django Admin. Su CSS Tailwind aislado se
  compila a `recursos/css/admin-panel-built.css` sin incluir Preflight.
  `plantillas/admin/index.html` presenta la portada del Admin como dashboard,
  conserva la barra lateral y los enlaces existentes de Django y consulta los
  contadores por medio de `aplicaciones/panel/templatetags/admin_dashboard.py`.
  Cada indicador, acceso y enlace de actividad respeta los permisos de la
  cuenta autenticada; los registros y formularios nativos siguen sin cambios.
- `archivos/` es el destino de las cargas multimedia y no se versiona.
- `pruebas/` contiene pruebas de integración de las rutas, permisos y formularios.
- `pruebas/e2e/` valida con Playwright el carrito, la cotización, la galería y el
  menú responsive.

La interfaz usa una grilla de 12 columnas, dos familias tipográficas y
variantes responsive. El mega menú agrupa el catálogo; las tarjetas y el detalle
usan imágenes locales de muestra y pueden enlazarse a recursos administrados.
Las animaciones incluyen marquee, reveal, máscaras tipográficas, texto split y
scramble, tarjetas apiladas y una secuencia de packaging ligada al scroll. Se
desactivan o simplifican con `prefers-reduced-motion`.

## Desarrollo local

1. Crea y activa un entorno virtual.
2. Instala Django con `pip install -r requirements.txt`.
3. Ejecuta `python manage.py migrate` y `python manage.py createsuperuser`.
4. Con Node.js/npm instalados, ejecuta `npm install` y `npm run css:build`.
5. Inicia el servidor con `python manage.py runserver`.
6. Para ejecutar Playwright, instala Chrome/Chromium y corre `npm run test:e2e`.

La configuración WSGI/ASGI usa producción. Antes del despliegue define
`DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS` y los orígenes permitidos en
`DJANGO_CSRF_TRUSTED_ORIGINS`.

## Escalabilidad y operación

- En producción el sitio admite PostgreSQL mediante `DJANGO_DB_ENGINE`,
  `DJANGO_DB_NAME`, credenciales y `DJANGO_DB_HOST`; conserva
  `CONN_MAX_AGE=60` y comprobaciones de salud de conexiones.
- Redis puede compartir caché y sesiones con `DJANGO_CACHE_URL=redis://...`
  y `DJANGO_SESSION_ENGINE=django.contrib.sessions.backends.cache`.
- El mega menú usa caché compartido y se invalida al crear, editar o borrar
  categorías y productos.
- Los activos estáticos usan manifiesto en producción y deben servirse mediante
  `collectstatic` y almacenamiento CDN o del proveedor.
- `/healthz/` permite comprobaciones de instancia y `/robots.txt` y
  `/sitemap.xml` preparan la indexación pública.

## Galerías y asistente

- Los recursos multimedia administrados pueden publicarse como imágenes, videos
  o audios desde Django Admin. La galería pública está disponible en
  `/catalogo/galeria/` y permite filtros por tipo.
- Los productos conservan su galería existente y pueden seguir ampliándose
  desde el diálogo de luz.
- El asistente flotante (`/catalogo/agente/`) consulta únicamente el catálogo
  activo publicado en Django. Utiliza **Google Gemini Interactions API**
  (`gemini-3.8-flash`) cuando `GEMINI_API_KEY` está configurada y hace fallback
  automático al motor local del catálogo si no hay clave o falla la red.
- El acceso administrativo (`/panel/` y `/admin/`) comparte verificación
  **2FA TOTP** (`django-otp`) para cuentas enroladas, además de RBAC por
  permisos de modelo en catálogo, contenidos, pagos y alertas.
- Los límites de subida están alineados a **95 MB** (`DATA_UPLOAD_MAX_MEMORY_SIZE`,
  Nginx `client_max_body_size 95M;` y validación previa en JS) bajo el tope de
  100 MB de Cloudflare.

## Conexión con Cloudflare

- Crea el registro DNS `A` o `CNAME` del dominio hacia el servidor público.
- Configura HTTPS y redirige `www` al dominio raíz según la preferencia de
  Cloudflare.
- En producción agrega el dominio y `www` a `DJANGO_ALLOWED_HOSTS` y la URL
  HTTPS a `DJANGO_CSRF_TRUSTED_ORIGINS`.
- Sirve `/static/` y `/media/` mediante almacenamiento persistente y caché
  CDN; no uses SQLite ni archivos locales efímeros en varias instancias.

## Gestión del contenido

En `/admin/`, el personal autorizado puede crear, editar, publicar, archivar y
eliminar contenido, taxonomías, productos y recursos. Las vistas públicas solo
muestran contenido editorial publicado cuya fecha no sea futura. Los mensajes
de contacto también se almacenan en el panel para darles seguimiento.

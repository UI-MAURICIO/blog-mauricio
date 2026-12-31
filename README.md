# Implementación Digital

Estudio digital que combina journal editorial, diseño de packaging y soluciones
de operación empresarial. Construido con Django, Tailwind CSS y JavaScript sin
framework para las interacciones del catálogo.

## Requisitos

- Python 3.12 o posterior.
- Node.js 18 o posterior y npm.
- SQLite para desarrollo local (incluido con Python).
- PostgreSQL y credenciales solo para despliegues que lo requieran.

Las versiones JavaScript quedan fijadas en `package-lock.json`; las dependencias
Python y sus rangos compatibles están declarados en `requirements.txt`.

## Inicio rápido en Linux/macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
npm ci
npm run css:build
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

## Inicio rápido en Windows (PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
npm ci
npm run css:build
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Abre `http://127.0.0.1:8000/`. Para reiniciar el contenido de ejemplo en otra
instalación, las migraciones incluyen categorías y productos iniciales. Crea un
superusuario nuevo en cada equipo; las cuentas no se incluyen en el respaldo.
`.env.example` documenta variables de entorno para producción, pero Django no
carga automáticamente archivos `.env`.

Rutas principales:

- `/`: portada editorial con sistemas, packaging y artículos recientes.
- `/catalogo/`: soluciones de packaging, diseño y sistemas operativos.
- `/catalogo/<slug>/`: detalle, galería ampliable y acción fija para añadir a la selección.
- `/publicaciones/`, `/proyectos/` y `/servicios/`: contenido editorial y profesional.
- `/buscar/`: búsqueda global con filtros.
- `/contacto/`: formulario con protección CSRF que recibe los ítems elegidos.
- `/panel/iniciar-sesion/`: acceso visual para cuentas de superusuario.
- `/panel/`: centro de control exclusivo para superusuarios.
- `/panel/publicaciones/`, `/panel/proyectos/` y `/panel/servicios/`: gestión
  editorial y profesional desde el panel.
- `/panel/catalogo/productos/`, `/panel/catalogo/categorias/`,
  `/panel/catalogo/etiquetas/` y `/panel/catalogo/recursos/`: catálogo y
  biblioteca multimedia.
- `/panel/contacto/`: consulta y seguimiento de mensajes entrantes. Usuarios,
  grupos y permisos se administran también desde `/panel/usuarios/` y
  `/panel/permisos/` (catálogo en `/panel/permisos/catalogo/`); los
  superusuarios siguen gestionándose en Django Admin.
- `/panel/documentacion/`: guías privadas de gestión y operación del sitio.
- `/admin/`: dashboard adaptativo con métricas reales, actividad reciente y
  accesos a los módulos; conserva la navegación, listados, filtros y
  formularios de Django Admin.

El carrito es una lista persistente en **USD** para combinar productos y
servicios y generar un **presupuesto formal** (`PRES-XXXX`) recalculado en
servidor. La pasarela híbrida (`/pagos/`) soporta cobros automáticos con
**Stripe Checkout** (verificación sincrónica y webhook HMAC) y **PayPal Orders
v2** (modo Sandbox local si no hay claves Live) además de pagos directos con
comprobante privado (Zelle, Binance Pay/USDT, Pago Móvil, Transferencia y Ubii
Pagos). El asistente comercial (`/catalogo/agente/`) usa **Google Gemini API**
(`gemini-3.8-flash`) cuando `GEMINI_API_KEY` está definida y cuenta con un motor
local de respaldo. El catálogo inicial usa ejemplos editables desde `/panel/` y
Django Admin.

Para seguridad y operación en producción detrás de Cloudflare:
- Límites de subida alineados a **95 MB** (`DATA_UPLOAD_MAX_MEMORY_SIZE`, Nginx y
  validación preventiva en navegador) para evitar errores `413`.
- **2FA TOTP** exigido tanto en `/admin/` como en `/panel/` para cuentas con
  dispositivo confirmado, `django-axes`, `django-csp` 4.x y RBAC estricto.
- Alertas móviles y WhatsApp (Meta Cloud API, CallMeBot, Telegram, ntfy,
  Webhook y SMTP) despachadas en paralelo y en segundo plano.
- Respaldos compatibles con Docker Compose y PostgreSQL nativo mediante
  `despliegue/proxmox/backup_postgres.sh`.

Para validar la interfaz con Playwright, instala un navegador con
`npx playwright install chromium` y ejecuta `npm run test:e2e`. Si ya tienes
Chrome/Chromium instalado en otra ruta, configura
`PLAYWRIGHT_CHROMIUM_EXECUTABLE=/ruta/al/navegador`. Consulta
[la documentación de arquitectura](documentacion/arquitectura.md) para los
componentes, animaciones, pruebas y configuración de producción.

## Respaldo portable

El ZIP de respaldo contiene código, migraciones, documentación, pruebas,
recursos y archivos multimedia cargados. Omite `node_modules`, entornos
virtuales, la base local `db.sqlite3` y credenciales `.env`; reinstálalos con
los pasos anteriores. La base de datos de ejemplo se reconstruye ejecutando
`python manage.py migrate`.

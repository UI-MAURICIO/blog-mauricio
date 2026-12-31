# Guía de Despliegue en Hosting Local (Servidor Dedicado / Proxmox VE) + Cloudflare

Esta guía detalla la arquitectura y las alternativas completas para publicar **Implementación Digital** (`blog-mauricio`) desde un **servidor local** conectado a tu dominio mediante **Cloudflare**, con PostgreSQL, Redis, Nginx, Gunicorn, 2FA TOTP en `/admin/`, `django-axes`, `django-csp` y respaldos diarios.

---

## 1. Dimensionamiento del servidor local / Proxmox

- **VM Linux (Ubuntu Server 24.04 LTS / Debian 12)** o **PC dedicada Linux**:
  - **CPU:** 2 a 4 vCPU (`host` CPU type en Proxmox para mejor rendimiento de PBKDF2 y PostgreSQL).
  - **RAM:** 4 GB mínimo (8 GB recomendado con PostgreSQL + Redis + Gunicorn + Nginx + `cloudflared`).
  - **Disco:** 40 GB SSD/NVMe (`virtio-scsi`, discard activado) + respaldos automáticos diarios.
  - **Python:** 3.12 o superior (Django 6.1 requiere Python `>=3.12`).

---

## 2. Alternativas para conectar tu hosting local con Cloudflare

### Alternativa A (Recomendada): Cloudflare Tunnel (`cloudflared`)
Ideal para servidores locales en casa u oficina:
- **No necesitas abrir puertos (ni 80 ni 443) en tu router** ni contratar IP pública fija.
- Funciona incluso detrás de CGNAT / IP dinámica.
- Tráfico saliente cifrado desde tu servidor hacia la red edge de Cloudflare.

**Pasos en Cloudflare Zero Trust (`one.dash.cloudflare.com`):**
1. Ve a **Networks → Tunnels → Create a tunnel → Cloudflared**.
2. Nómbralo `blog-mauricio-local` y copia el **Tunnel Token** (`eyJhI...`).
3. En **Public Hostname**, agrega dos rutas apuntando al Nginx local:
   - `impulsodigital.com.de` → `http://nginx:80` *(si usas Docker)* o `http://127.0.0.1:80` *(si usas instalación nativa)*.
   - `www.impulsodigital.com.de` → `http://nginx:80` *(o `http://127.0.0.1:80`)*.
4. Pega el token en tu `.env` como `CLOUDFLARE_TUNNEL_TOKEN=<tu-token>`.

### Alternativa B: DNS Proxy (nube naranja) + Port Forwarding + Certificado de Origen
Solo si tienes IP pública (o DDNS) y control total del router:
1. Crea registros `A` en Cloudflare (`impulsodigital.com.de` y `www`) con **Proxy activado (nube naranja)**.
2. Redirige en tu router únicamente el puerto `443` TCP al servidor local (idealmente filtrando en firewall solo IPs de Cloudflare).
3. En Cloudflare → **SSL/TLS → Origin Server → Create Certificate**, instala el certificado en Nginx (puerto `443 ssl`) y selecciona **SSL/TLS: Full (Strict)**.

---

## 3. Configuración obligatoria en el panel de Cloudflare

Para que la política **CSP**, **HSTS**, **2FA**, el **chat en tiempo real** y el **streaming de video** operen sin conflictos:

| Sección Cloudflare | Ajuste recomendado | Motivo |
|---|---|---|
| **SSL/TLS → Overview** | **Full (Strict)** *(o Full en Tunnel)* | Evita bucles `ERR_TOO_MANY_REDIRECTS` y mantiene cifrado extremo a extremo. |
| **SSL/TLS → Edge Certificates** | Activar **Always Use HTTPS**, **TLS 1.3** y **Automatic HTTPS Rewrites** | Refuerza el HSTS de 1 año que ya emite Django en producción. |
| **Speed → Optimization** | **Desactivar Rocket Loader** | Evita que Cloudflare inyecte scripts externos que chocan con la política estricta `django-csp`. |
| **Caching → Cache Rules** | **Bypass Cache** para `/admin/*`, `/panel/*`, `/cuenta/*`, `/contacto/*` | Garantiza que sesiones, CSRF, chat en tiempo real y presupuestos nunca se cacheen. |
| **Caching → Cache Rules** | **Cache Everything** para `/static/*` y `/media/*` | Descarga el ancho de banda de tu servidor local (CSS, imágenes y videos). |
| **Security → Bots / WAF** | Activar **Bot Fight Mode** y regla de Rate Limit en `/panel/iniciar-sesion/` y `/admin/login/` | Capa perimetral adicional antes de llegar a Nginx, `RateLimitMiddleware` y `django-axes`. |

---

## 4. Variables de entorno (`.env`)

Crea `/srv/blog-mauricio/.env` partiendo de `.env.example`:

```ini
DJANGO_SECRET_KEY=<genera-una-clave-aleatoria-de-64-caracteres>
DJANGO_ALLOWED_HOSTS=impulsodigital.com.de,www.impulsodigital.com.de,127.0.0.1,localhost
DJANGO_CSRF_TRUSTED_ORIGINS=https://impulsodigital.com.de,https://www.impulsodigital.com.de
DJANGO_SECURE_SSL_REDIRECT=true

DJANGO_DB_ENGINE=django.db.backends.postgresql
DJANGO_DB_NAME=blog_mauricio
DJANGO_DB_USER=blog_user
DJANGO_DB_PASSWORD=<contrasena-fuerte>
DJANGO_DB_HOST=127.0.0.1
DJANGO_DB_PORT=5432

DJANGO_CACHE_URL=redis://127.0.0.1:6379/1
DJANGO_SESSION_ENGINE=django.contrib.sessions.backends.cached_db

DJANGO_RATELIMIT_ENABLED=true
DJANGO_AXES_ENABLED=true
DJANGO_AXES_FAILURE_LIMIT=5
DJANGO_AXES_COOLOFF_MINUTES=30
DJANGO_OTP_ISSUER=Implementación Digital
DJANGO_OTP_ENFORCE_UNENROLLED=true

DJANGO_EMAIL_HOST=smtp.tu-proveedor.com
DJANGO_EMAIL_PORT=587
DJANGO_EMAIL_HOST_USER=no-reply@impulsodigital.com.de
DJANGO_EMAIL_HOST_PASSWORD=<password-smtp>
DJANGO_CONTACTO_NOTIFICACION_EMAIL=comercial@impulsodigital.com.de
STUDIO_WHATSAPP_NUMBER=584241337866

# Obligatorio si usas Docker + Cloudflare Tunnel (--profile cloudflare)
CLOUDFLARE_TUNNEL_TOKEN=<token-del-tunel-de-cloudflare>
```

---

## 5. Instalación en el servidor local

### Opción 1 — Docker Compose + Cloudflare Tunnel (más rápida y reproducible)

```bash
cd /srv/blog-mauricio/despliegue/proxmox
docker compose --profile cloudflare up -d --build
docker compose exec web python manage.py migrate
docker compose exec web python manage.py collectstatic --noinput
docker compose exec web python manage.py createsuperuser
docker compose exec web python manage.py activar_2fa <tu-superusuario>
```

### Opción 2 — Instalación nativa en Linux (`systemd` + Nginx + `cloudflared`)

```bash
cd /srv/blog-mauricio
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

set -a && source .env && set +a
export DJANGO_SETTINGS_MODULE=config.settings.produccion

python manage.py migrate
python manage.py collectstatic --noinput
python manage.py createsuperuser
python manage.py activar_2fa <tu-superusuario>

sudo cp despliegue/proxmox/blog-mauricio.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now blog-mauricio

sudo cp despliegue/proxmox/nginx.conf /etc/nginx/sites-available/blog-mauricio
sudo ln -sf /etc/nginx/sites-available/blog-mauricio /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx

# Instalar servicio nativo de Cloudflare Tunnel
sudo cloudflared service install "$CLOUDFLARE_TUNNEL_TOKEN"
sudo systemctl enable --now cloudflared
```

---

## 6. Optimizar videos antes de subir y respaldos automáticos

1. **Comprimir videos pesados** en `archivos/recursos/` y `recursos/videos/` con `ffmpeg -movflags +faststart` para reproducción inmediata por HTTP Range (206) y respetar el límite de 100 MB de Cloudflare Free.
2. **Respaldos diarios:** programa `despliegue/proxmox/backup_postgres.sh` en `crontab` (`0 3 * * *`) + snapshots en Proxmox Backup Server.
3. **Verificación final en producción:**
   - `curl -i https://impulsodigital.com.de/healthz/` → `200 OK` (`{"status": "ok"}`)
   - Verificar cabeceras `Content-Security-Policy`, `Strict-Transport-Security` y `X-Frame-Options: DENY`.
   - Verificar acceso a `/admin/` pidiendo el código 2FA TOTP de 6 dígitos.
   - Confirmar en los logs que la IP del visitante es su IP real (`CF-Connecting-IP`) y no `127.0.0.1`.

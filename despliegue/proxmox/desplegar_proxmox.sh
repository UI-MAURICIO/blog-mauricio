#!/usr/bin/env bash
set -euo pipefail

# Despliegue automatizado de Impulso Digital en Proxmox (Docker + PostgreSQL + Redis + Nginx + Cloudflare Tunnel)
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
COMPOSE_DIR="$ROOT_DIR/despliegue/proxmox"
ENV_FILE="$ROOT_DIR/.env"

echo "==> Verificando archivo .env en $ENV_FILE"
if [ ! -f "$ENV_FILE" ]; then
    echo "ERROR: No existe $ENV_FILE."
    echo "Copia .env.example a .env y completa DJANGO_SECRET_KEY, DJANGO_DB_PASSWORD y CLOUDFLARE_TUNNEL_TOKEN."
    exit 1
fi

echo "==> Preparando carpetas multimedia con permisos para contenedor"
APP_UID="${APP_UID:-1000}"
APP_GID="${APP_GID:-1000}"
mkdir -p "$ROOT_DIR/archivos/pagos/comprobantes" "$ROOT_DIR/archivos/recursos"
chown -R "${APP_UID}:${APP_GID}" "$ROOT_DIR/archivos" 2>/dev/null || chmod -R a+rwX "$ROOT_DIR/archivos" || true

cd "$COMPOSE_DIR"
ln -sfn "$ENV_FILE" "$COMPOSE_DIR/.env"
echo "==> Asegurando permisos del volumen de estáticos para UID:GID ${APP_UID}:${APP_GID}"
docker compose run --rm --user 0 --no-deps --entrypoint sh web -c "chown -R ${APP_UID}:${APP_GID} /app/staticfiles" 2>/dev/null || true

echo "==> Construyendo y levantando servicios (PostgreSQL, Redis, Django, Nginx, Cloudflared)"
if grep -qE '^CLOUDFLARE_TUNNEL_TOKEN=.+$' "$ENV_FILE"; then
    docker compose --profile cloudflare up -d --build
else
    echo "AVISO: CLOUDFLARE_TUNNEL_TOKEN vacío; levantando sin perfil cloudflare."
    docker compose up -d --build
fi

echo "==> Esperando arranque saludable de Django..."
sleep 6
docker compose exec -T web python manage.py check --deploy --settings=config.settings.produccion
docker compose exec -T web python manage.py verificar_sistema --strict --settings=config.settings.produccion

if [ "${CARGAR_DATOS_INICIALES:-0}" = "1" ]; then
    echo "==> Cargando contenido inicial (productos, servicios, journal, proyectos, videos y configuración)"
    docker compose exec -T web python manage.py loaddata despliegue/proxmox/datos_iniciales.json
fi

echo "==> Verificando /healthz/ en Nginx local..."
curl -fsS http://127.0.0.1/healthz/ && echo ""
echo "==> ¡Despliegue completado! Si es primera instalación, crea tu superusuario root:"
echo "    docker compose exec web python manage.py createsuperuser"
echo "    docker compose exec web python manage.py activar_2fa <tu_usuario_root>"

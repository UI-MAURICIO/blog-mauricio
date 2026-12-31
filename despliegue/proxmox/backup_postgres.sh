#!/usr/bin/env bash
set -euo pipefail
umask 077

# Respaldo diario automatizado para Proxmox (PostgreSQL + archivos multimedia)
# Programar en cron: 0 3 * * * /srv/blog-mauricio/despliegue/proxmox/backup_postgres.sh

BACKUP_DIR="${BACKUP_DIR:-/var/backups/blog-mauricio}"
APP_DIR="${APP_DIR:-/srv/blog-mauricio}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
STAMP="$(date +%Y-%m-%d_%H-%M-%S)"

mkdir -p "$BACKUP_DIR"

if [ -f "$APP_DIR/.env" ]; then
    while IFS= read -r line || [ -n "$line" ]; do
        line="${line%$'\r'}"
        case "$line" in
            ""|\#*) continue ;;
            DJANGO_DB_NAME=*|DJANGO_DB_USER=*|DJANGO_DB_PASSWORD=*|DJANGO_DB_HOST=*|DJANGO_DB_PORT=*)
                key="${line%%=*}"
                val="${line#*=}"
                if [[ "$val" == \"*\" && "$val" == *\" ]]; then
                    val="${val:1:${#val}-2}"
                elif [[ "$val" == \'*\' && "$val" == *\' ]]; then
                    val="${val:1:${#val}-2}"
                fi
                export "$key=$val"
                ;;
        esac
    done < "$APP_DIR/.env"
fi

DB_NAME="${DJANGO_DB_NAME:-blog_mauricio}"
DB_USER="${DJANGO_DB_USER:-blog_user}"
DB_HOST="${DJANGO_DB_HOST:-127.0.0.1}"
DB_PORT="${DJANGO_DB_PORT:-5432}"

echo "[$(date -Iseconds)] Respaldando PostgreSQL ($DB_NAME)..."
COMPOSE_FILE="$APP_DIR/despliegue/proxmox/docker-compose.yml"
if command -v docker >/dev/null 2>&1 && [ -f "$COMPOSE_FILE" ] && [ -n "$(docker compose -f "$COMPOSE_FILE" ps -q db 2>/dev/null || true)" ]; then
    docker compose -f "$COMPOSE_FILE" exec -T db pg_dump -U "$DB_USER" -Fc "$DB_NAME" \
        > "$BACKUP_DIR/db_${STAMP}.dump"
else
    PGPASSWORD="${DJANGO_DB_PASSWORD:-}" pg_dump \
        -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -Fc "$DB_NAME" \
        > "$BACKUP_DIR/db_${STAMP}.dump"
fi

echo "[$(date -Iseconds)] Respaldando multimedia ($APP_DIR/archivos)..."
tar -czf "$BACKUP_DIR/media_${STAMP}.tar.gz" -C "$APP_DIR" archivos

echo "[$(date -Iseconds)] Rotando respaldos mayores a ${RETENTION_DAYS} días..."
find "$BACKUP_DIR" -type f -mtime +"$RETENTION_DAYS" -delete

echo "[$(date -Iseconds)] Respaldo completado en $BACKUP_DIR"

#!/usr/bin/env bash
# Respaldo diario de PostgreSQL y MEDIA_ROOT: volcado, cifrado y envío fuera del servidor.
# Requiere: docker compose, openssl, rclone. Programar con cron en el host (ver docs/restauracion.md).
set -euo pipefail

cd "$(dirname "$0")/.."
set -a
# shellcheck disable=SC1091
. ./.env
set +a

: "${RESPALDO_CLAVE_FILE:?Define RESPALDO_CLAVE_FILE con la ruta al archivo de clave de cifrado}"
: "${RCLONE_DESTINO:?Define RCLONE_DESTINO, por ejemplo remoto:lari-respaldos}"

DIR_RESPALDOS="${DIR_RESPALDOS:-/var/respaldos/lari}"
FECHA="$(date +%F)"
mkdir -p "$DIR_RESPALDOS"

db="$DIR_RESPALDOS/db-$FECHA.dump"
media="$DIR_RESPALDOS/media-$FECHA.tar.gz"

docker compose exec -T db pg_dump -Fc -U "$POSTGRES_USER" "$POSTGRES_DB" > "$db"
docker compose exec -T web tar -czf - -C /app media > "$media"

for archivo in "$db" "$media"; do
  openssl enc -aes-256-cbc -pbkdf2 -salt -in "$archivo" -out "$archivo.enc" -pass "file:$RESPALDO_CLAVE_FILE"
  sha256sum "$archivo.enc" > "$archivo.enc.sha256"
  rm -f "$archivo"
done

rclone copy "$DIR_RESPALDOS" "$RCLONE_DESTINO" --include "*-$FECHA.*"

# Retención local de 14 días; las copias externas las gestiona el destino.
find "$DIR_RESPALDOS" -type f -mtime +14 -delete
echo "Respaldo $FECHA completado y enviado a $RCLONE_DESTINO"

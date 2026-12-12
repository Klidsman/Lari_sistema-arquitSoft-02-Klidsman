#!/usr/bin/env bash
# Actualiza el sistema: respalda antes de migrar, construye, migra y levanta los servicios.
set -euo pipefail

cd "$(dirname "$0")/.."

if [ -n "$(docker compose ps -q db 2>/dev/null)" ]; then
  echo "Respaldo previo a la migración..."
  ./scripts/respaldo.sh
else
  echo "Primer despliegue: no hay base de datos previa que respaldar."
fi

docker compose build
docker compose up -d db redis
docker compose run --rm web python manage.py migrate --noinput
docker compose up -d --remove-orphans

echo "Esperando a que web responda..."
for _ in $(seq 1 30); do
  estado="$(docker compose ps --format '{{.Health}}' web || true)"
  if [ "$estado" = "healthy" ]; then
    echo "Despliegue completado."
    exit 0
  fi
  sleep 5
done

echo "web no quedó healthy. Revisa: docker compose logs web" >&2
exit 1

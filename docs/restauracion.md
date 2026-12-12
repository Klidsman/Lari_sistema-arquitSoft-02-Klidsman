# Respaldo, restauración y despliegue

Este documento cubre el respaldo diario, la restauración completa y el despliegue en la VM.
Los scripts están en `scripts/`. Ninguno de estos pasos se ha ejecutado todavía contra la VM
real: el estado de verificación se indica en la última sección.

## 1. Respaldo diario

`scripts/respaldo.sh` hace, en orden:

1. `pg_dump -Fc` de la base de datos (desde el contenedor `db`).
2. `tar` de `MEDIA_ROOT` (desde el contenedor `web`).
3. Cifrado de ambos con `openssl enc -aes-256-cbc -pbkdf2`, con la clave en `RESPALDO_CLAVE_FILE`.
4. Hash SHA-256 de cada archivo cifrado (`*.enc.sha256`).
5. Envío fuera del servidor con `rclone copy` a `RCLONE_DESTINO`.
6. Borrado local de archivos con más de 14 días.

Programación en el host con cron, a las 02:00:

```cron
0 2 * * * cd /opt/lari && ./scripts/respaldo.sh >> /var/log/lari-respaldo.log 2>&1
```

Requisitos en la VM: `docker compose`, `openssl`, `rclone` configurado con el destino remoto.
La clave de cifrado debe guardarse fuera del repositorio y fuera del servidor, con permisos `600`.
**Sin esa clave, los respaldos no se pueden descifrar.**

## 2. Verificar un respaldo

Hacer esto al menos una vez al mes, en un entorno aislado:

```bash
sha256sum -c db-AAAA-MM-DD.dump.enc.sha256
openssl enc -d -aes-256-cbc -pbkdf2 -in db-AAAA-MM-DD.dump.enc -out db.dump -pass file:/ruta/a/la/clave
pg_restore --list db.dump > /dev/null && echo "volcado válido"
```

## 3. Restauración completa

1. Levantar solo la base y Redis en un entorno limpio:

   ```bash
   docker compose up -d db redis
   ```

2. Descifrar y restaurar la base:

   ```bash
   openssl enc -d -aes-256-cbc -pbkdf2 -in db-AAAA-MM-DD.dump.enc -out db.dump -pass file:/ruta/clave
   docker compose exec -T db pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists < db.dump
   ```

3. Restaurar `MEDIA_ROOT`:

   ```bash
   openssl enc -d -aes-256-cbc -pbkdf2 -in media-AAAA-MM-DD.tar.gz.enc -out media.tar.gz -pass file:/ruta/clave
   docker compose run --rm -T web tar -xzf - -C /app < media.tar.gz
   ```

4. Levantar la aplicación con `./scripts/desplegar.sh`. Ese script respalda antes de migrar,
   así que en una restauración de prueba conviene quitar `RCLONE_DESTINO` del `.env` o
   apuntarlo a un destino de pruebas.

5. Comprobar `https://<dominio>/healthz/`: debe responder `200` con `"estado": "ok"`.

## 4. Despliegue y actualización

```bash
cp .env.ejemplo .env          # completar los valores; no commitear
./scripts/desplegar.sh
```

El script:

- hace un respaldo antes de migrar (si ya existe una base);
- construye la imagen;
- levanta `db` y `redis`;
- ejecuta `migrate`;
- levanta el resto de servicios y espera a que `web` esté `healthy`.

Para crear la primera cuenta de Administrador de plataforma, después del primer despliegue:

```bash
docker compose exec web python manage.py crear_admin_plataforma --email correo@dominio.com
```

Para probar el correo:

```bash
docker compose exec web python manage.py enviar_correo_prueba --destinatario correo@dominio.com
```

## 5. Estado de verificación

Verificado en Docker Desktop (proyecto `lari-prueba`, `LARI_DOMINIO=localhost`), el 5 de diciembre de 2026:

| Paso | Estado |
|---|---|
| `docker compose config` | Verificado: sintaxis y variables válidas. |
| Imagen `web` y `collectstatic` | Verificado: 133 archivos estáticos. |
| Migraciones dentro de Compose | Verificado: todas aplicadas; la base tiene el trigger de auditoría. |
| `web` healthy, `worker` con colas `correo,general` | Verificado. |
| Caddy: `/healthz/` 200, `/static/` 200 por Caddy, `/media/` 404, HTTP redirige a HTTPS | Verificado. |
| `/healthz/` con Redis caído | Verificado: 503; al volver, 200. |
| `check --deploy` dentro del contenedor | Verificado: sin advertencias. |
| `enviar_correo_prueba` con backend de consola | Verificado. |
| Respaldo: `pg_dump -Fc`, `tar` de media, cifrado y descifrado con `openssl` | Verificado: el hash del volcado coincide tras el ciclo. |
| Restauración en base nueva | Verificado: 69 migraciones y 49 tablas, igual que el original, y el trigger presente. |
| `POST /healthz/` | Devuelve `403` por CSRF antes de llegar a la vista; la prueba de contrato usa el cliente de pruebas, que no aplica CSRF y devuelve `405`. |
| Envío real por Resend | **Pendiente**: requiere dominio verificado (SPF, DKIM, DMARC) y credenciales. |
| Certificado TLS público | **Pendiente**: requiere DNS público apuntando a la VM. |
| `scripts/respaldo.sh` completo con `rclone` y cron | **Pendiente**: depende de `rclone` y de la VM; en Windows solo se probaron sus pasos. |
| Sentry | Desactivado hasta definir `SENTRY_DSN`. |

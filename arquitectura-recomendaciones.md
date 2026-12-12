# Recomendaciones de arquitectura: sistema interno Django (30 usuarios)

Este documento describe los cambios a implementar en el sistema, en orden de prioridad. Está pensado para que un agente de código lo ejecute paso a paso, verificando el criterio de aceptación de cada tarea antes de pasar a la siguiente.

---

## 1. Contexto

**Stack actual (según el diagrama):**

- Navegador con HTMX (fragmentos, SSE).
- Balanceador de carga (referencia).
- Gunicorn como servidor WSGI.
- Django 5.2 como monolito modular.
- PostgreSQL para datos y auditoría.
- Redis como broker de Celery y como caché (referencia).
- Celery para correo y reintentos.
- Correo SMTP sin configurar.
- MEDIA_ROOT en disco local para archivos Excel y actas.

**Carga esperada:** unos 30 usuarios. El sistema es interno.

**Objetivo:** simplicidad operativa, despliegue reproducible en una sola VM y bajo costo de mantenimiento. No se busca escalar horizontalmente.

---

## 2. Arquitectura objetivo

```
Usuario (navegador + HTMX)
        │ HTTPS
        ▼
   Caddy / Nginx  ──── sirve /static/ y /media/ protegido
        │ HTTP (127.0.0.1)
        ▼
    Gunicorn ──► Django 5.2 (monolito modular) ──► PostgreSQL
                     │
                     ├──► MEDIA_ROOT (disco local, con respaldo)
                     └──► Redis (solo broker de Celery, con AOF)
                              │
                              ▼
                        Celery worker ──► Proveedor SMTP transaccional
```

Todos los servicios corren en una VM con Docker Compose.

---

## 3. Principios que debe respetar el agente

1. **No introducir componentes nuevos** salvo que esta guía lo indique.
2. **Un cambio por pull request** o commit lógico, con su prueba correspondiente.
3. **No modificar datos de producción** sin confirmación explícita del equipo.
4. **Nunca commitear secretos.** Toda configuración sensible entra por variables de entorno.
5. **No eliminar apps ni modelos** sin confirmación. Las migraciones destructivas requieren revisión humana.
6. Si una tarea depende de una decisión de negocio no documentada, **preguntar antes de implementar**.

---

## 4. Tareas de implementación (en orden de prioridad)

### Tarea 1: Configurar correo transaccional

**Objetivo:** que el sistema pueda enviar correos en producción.

**Pasos:**
- Elegir un proveedor transaccional: Resend el gratuito.
- Configurar `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS` y `DEFAULT_FROM_EMAIL` desde variables de entorno.
- En desarrollo, usar `django.core.mail.backends.console.EmailBackend`.
- Verificar SPF, DKIM y DMARC del dominio remitente con el proveedor.
- Agregar un comando de gestión `enviar_correo_prueba` que envíe un correo de verificación.

**Criterio de aceptación:**
- [ ] El comando de prueba entrega un correo real en producción.
- [ ] En desarrollo los correos se imprimen en consola y no se envían.

---

### Tarea 2: Hacer idempotentes las tareas de correo

**Objetivo:** que un reintento de Celery nunca envíe el mismo correo dos veces.

**Pasos:**
- Crear un modelo `RegistroCorreo` con los campos `clave_idempotencia` (único), `destinatario`, `asunto`, `estado` y `creado_en`.
- Generar la clave a partir del tipo de evento y el identificador de la entidad, por ejemplo `acta-123-notificacion-v1`.
- Antes de enviar, buscar la clave. Si ya existe con estado `enviado`, no volver a enviar.
- Marcar el estado como `enviado` solo después de que el proveedor confirme el envío.

**Criterio de aceptación:**
- [ ] Una prueba que ejecuta la misma tarea dos veces verifica que solo se envía un correo.
- [ ] La restricción de unicidad existe en la base de datos, no solo en el código.

---

### Tarea 3: Ajustar Redis

**Objetivo:** que Redis sea confiable como broker y que no pierda tareas pendientes.

**Pasos:**
- Eliminar la configuración de caché basada en Redis (`CACHES`), salvo que se justifique con un perfilado. Si se mantiene, usar una base lógica distinta a la del broker.
- Activar persistencia AOF en la configuración del contenedor de Redis:
  ```
  appendonly yes
  maxmemory-policy noeviction
  ```
- Usar `noeviction` garantiza que Redis nunca descarte mensajes de la cola.
- Hacer que la conexión del broker lea su URL desde `CELERY_BROKER_URL`.

**Criterio de aceptación:**
- [ ] `redis-cli CONFIG GET appendonly` devuelve `yes`.
- [ ] `redis-cli CONFIG GET maxmemory-policy` devuelve `noeviction`.
- [ ] Reiniciar el contenedor de Redis no pierde tareas pendientes.

---

### Tarea 4: Endurecer Celery

**Objetivo:** que las tareas fallidas se reintenten con control y que los fallos queden registrados.

**Configuración recomendada en `settings`:**

```python
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_REJECT_ON_WORKER_LOST = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TASK_TIME_LIMIT = 300
CELERY_TASK_SOFT_TIME_LIMIT = 270
```

**Pasos:**
- Definir reintentos con backoff exponencial y jitter en las tareas que usan red (correo, notificaciones):
  ```python
  @shared_task(
      bind=True,
      autoretry_for=(ConnectionError, TimeoutError),
      retry_backoff=True,
      retry_backoff_max=600,
      retry_jitter=True,
      max_retries=5,
  )
  ```
- Registrar cada fallo definitivo en un log estructurado o en una tabla `FalloTarea`.
- Separar colas por tipo de trabajo: `correo` y `general`. Asignarlas con `-Q correo,general` en el worker.
- Confirmar que las tareas de correo usen la idempotencia de la Tarea 2.

**Criterio de aceptación:**
- [ ] Una tarea que falla por red se reintenta con espera creciente.
- [ ] Después del último reintento, el fallo queda registrado.
- [ ] Los workers arrancan por cola y el comando está documentado en el `docker-compose.yml`.

**Alternativa opcional:** si se quiere eliminar Redis por completo, se puede migrar a `django-q2` o `Procrastinate`, que usan PostgreSQL como cola. Esto requiere aprobación del equipo antes de implementarse.

---

### Tarea 5: Hacer la auditoría de solo inserción

**Objetivo:** que los registros de auditoría no puedan modificarse ni borrarse.

**Pasos:**
- En la capa de modelos, sobrescribir `save()` y `delete()` para lanzar excepción si el registro ya existe.
- En la capa de base de datos, crear un rol de aplicación distinto del propietario de las tablas y revocar permisos:
  ```sql
  REVOKE UPDATE, DELETE ON TABLE auditoria_registro FROM rol_aplicacion;
  ```
- Confirmar que las migraciones se ejecutan con un rol distinto al de la aplicación en tiempo de ejecución.
- Opcional: agregar un trigger que rechace `UPDATE` y `DELETE` como segunda capa.

**Criterio de aceptación:**
- [ ] Una prueba intenta modificar un registro de auditoría y falla.
- [ ] Una consulta con el rol de aplicación `UPDATE` sobre la tabla de auditoría devuelve error de permisos.

---

### Tarea 6: Respaldos de PostgreSQL y MEDIA_ROOT

**Objetivo:** poder restaurar el sistema completo ante una pérdida del servidor.

**Pasos:**
- Crear un script `scripts/respaldo.sh` que ejecute:
  ```bash
  pg_dump -Fc -h db -U $POSTGRES_USER $POSTGRES_DB > respaldo_db_$(date +%F).dump
  tar -czf respaldo_media_$(date +%F).tar.gz -C /app media
  ```
- Cifrar los respaldos con `gpg` o `age` antes de enviarlos.
- Enviarlos fuera del servidor (almacenamiento externo, por ejemplo con `rclone` a un bucket o a otra máquina).
- Programar el respaldo diario con cron o un servicio de Compose dedicado.
- Conservar al menos 14 días de respaldos diarios.
- Documentar el procedimiento de restauración en `docs/restauracion.md`.

**Criterio de aceptación:**
- [ ] Un respaldo se genera cada día y queda fuera del servidor.
- [ ] Una restauración de prueba en un entorno aislado recupera la base de datos y los archivos.
- [ ] El procedimiento de restauración fue ejecutado al menos una vez y está documentado.

---

### Tarea 7: Reemplazar el balanceador con Caddy o Nginx

**Objetivo:** terminar TLS y servir archivos estáticos sin depender de un balanceador.

**Pasos:**
- Ejecutar `python manage.py collectstatic` durante la construcción de la imagen.
- Configurar Gunicorn para escuchar solo en `127.0.0.1:8000` o en la red interna de Compose.
- Configurar Caddy (recomendado, porque gestiona certificados automáticamente):
  ```
  dominio.ejemplo.com {
      handle_path /static/* {
          root * /srv/static
          file_server
      }
      reverse_proxy web:8000
  }
  ```
- Servir `/media/` solo a usuarios autenticados. Preferir una vista de Django que devuelva el archivo con `FileResponse` tras verificar permisos, en lugar de exponer la carpeta directamente.
- Activar en Django:
  ```python
  SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
  SESSION_COOKIE_SECURE = True
  CSRF_COOKIE_SECURE = True
  ```

**Criterio de aceptación:**
- [ ] El sitio responde por HTTPS con certificado válido.
- [ ] Los estáticos se sirven sin pasar por Gunicorn.
- [ ] Gunicorn no es accesible desde fuera del host.

---

### Tarea 8: Resolver el conflicto entre SSE y Gunicorn

**Objetivo:** evitar que las conexiones SSE bloqueen los workers.

**Decisión recomendada:** usar polling de HTMX para este volumen de usuarios. Es más simple y no requiere cambiar de servidor.

**Pasos:**
- Reemplazar las conexiones SSE por polling en los fragmentos que lo necesiten:
  ```html
  <div hx-get="/notificaciones/fragmento/" hx-trigger="every 10s" hx-swap="outerHTML">
  ```
- Limitar el polling a las vistas que realmente necesitan actualizarse.
- Eliminar el código SSE y sus rutas si ya no se usan.

**Alternativa si SSE es indispensable:** cambiar Gunicorn a `--worker-class gthread --threads 50` y documentar el límite de conexiones simultáneas.

**Criterio de aceptación:**
- [ ] Las vistas con actualización automática se refrescan cada 10 segundos sin recargar la página.
- [ ] Con 30 pestañas abiertas, el servidor mantiene tiempos de respuesta normales.

---

### Tarea 9: Configuración por variables de entorno (12-factor)

**Objetivo:** un solo código base para desarrollo, pruebas y producción.

**Pasos:**
- Separar la configuración en `settings/base.py`, `settings/desarrollo.py` y `settings/produccion.py`.
- Leer todos los valores sensibles con `django-environ` o `os.environ`.
- En producción:
  - `DEBUG = False`
  - `ALLOWED_HOSTS` y `CSRF_TRUSTED_ORIGINS` desde variables de entorno.
  - `SECRET_KEY` obligatoria desde entorno. La aplicación debe fallar al arrancar si no existe.
- Crear un archivo `.env.ejemplo` sin valores reales, documentando cada variable.
- Verificar que `.env` esté en `.gitignore`.

**Criterio de aceptación:**
- [ ] `python manage.py check --deploy` no reporta advertencias críticas.
- [ ] La aplicación no arranca sin `SECRET_KEY`.

---

### Tarea 10: Monitoreo mínimo

**Objetivo:** enterarse de errores y caídas antes que los usuarios.

**Pasos:**
- Integrar Sentry con el SDK de Django y de Celery. Enviar solo errores, sin datos personales.
- Crear un endpoint `/healthz/` que verifique conexión a PostgreSQL y a Redis, y devuelva `200` o `503`.
- Configurar un monitor externo (UptimeRobot o Better Stack) sobre `/healthz/`.
- Emitir logs en formato JSON a stdout, para que Docker los recoja.
- Crear una alerta si el respaldo diario no se genera.

**Criterio de aceptación:**
- [ ] `/healthz/` responde `503` si PostgreSQL está detenido.
- [ ] Un error provocado de prueba aparece en Sentry.

---

### Tarea 11: Pruebas y CI

**Objetivo:** que los cambios no rompan los flujos principales.

**Pasos:**
- Configurar `pytest` con `pytest-django`.
- Escribir pruebas para: generación de actas, generación de Excel, envío de correo (con backend en memoria), permisos de acceso a archivos y auditoría de solo inserción.
- Agregar al pipeline de CI:
  - `python manage.py makemigrations --check --dry-run` (falla si faltan migraciones).
  - `pytest`.
  - `ruff` o `flake8` para estilo.
- Ejecutar las migraciones en una base de datos de prueba antes de desplegar.

**Criterio de aceptación:**
- [ ] El pipeline falla si hay migraciones sin crear.
- [ ] Los flujos principales tienen al menos una prueba automatizada.

---

### Tarea 12: Despliegue reproducible con Docker Compose

**Objetivo:** levantar o actualizar el sistema con un solo comando.

**Servicios esperados en `docker-compose.yml`:**
- `caddy`: TLS y estáticos.
- `web`: Gunicorn con Django.
- `worker`: Celery con colas `correo,general`.
- `db`: PostgreSQL con volumen persistente.
- `redis`: broker con AOF activado.
- `respaldo`: cron que ejecuta `scripts/respaldo.sh`.

**Pasos:**
- Usar volúmenes nombrados para `db`, `redis` y `media`.
- Ejecutar `migrate` y `collectstatic` en el arranque o en un paso explícito de despliegue, nunca en cada petición.
- Crear un script `scripts/desplegar.sh` que: haga respaldo previo, actualice la imagen, ejecute migraciones y reinicie servicios.
- Documentar en `README.md` los comandos de arranque, actualización y restauración.

**Criterio de aceptación:**
- [ ] `docker compose up -d` levanta todos los servicios sin intervención manual.
- [ ] `scripts/desplegar.sh` deja el sistema funcionando y crea un respaldo antes de migrar.

---

### Tarea 13 (opcional): Proteger los límites modulares

**Objetivo:** que las apps no dependan unas de otras de forma descontrolada.

**Pasos:**
- Evaluar `import-linter` para definir contratos entre apps.
- Documentar en `docs/adr/` cada decisión de arquitectura relevante, usando el formato ADR.

**Criterio de aceptación:**
- [ ] Existe al menos un contrato de importación verificado en CI, o una decisión documentada sobre por qué no se usa.

---

## 5. Elementos diferidos (no implementar ahora)

Estos componentes tienen sentido en otros escenarios. Implementarlos hoy agrega complejidad sin beneficio. Cada uno indica la condición que justificaría adoptarlo.

| Elemento | Cuándo considerarlo |
|---|---|
| Almacenamiento de objetos (S3, R2, MinIO) | Cuando haya más de un servidor de aplicación. |
| ASGI (Uvicorn o Daphne) | Cuando se necesite tiempo real real con muchas conexiones simultáneas. |
| PgBouncer | Cuando el número de conexiones a PostgreSQL cause problemas medibles. |
| Balanceador dedicado | Cuando haya más de una instancia de la aplicación. |
| Caché en Redis | Cuando el perfilado muestre consultas repetidas lentas. |
| Prometheus y Flower | Cuando Sentry y los logs no basten para diagnosticar problemas. |
| Recuperación point-in-time de PostgreSQL | Cuando el negocio exija pérdida de datos menor a 24 horas. |
| Microservicios | Cuando un módulo tenga un equipo propio y necesidades de escala distintas. |

---

## 6. Checklist final de aceptación

- [ ] Correo transaccional operativo en producción (Tarea 1).
- [ ] Tareas de correo idempotentes, con prueba automatizada (Tarea 2).
- [ ] Redis con AOF y `noeviction`, sin caché compartida con el broker (Tarea 3).
- [ ] Celery con reintentos, colas separadas y fallos registrados (Tarea 4).
- [ ] Auditoría protegida a nivel de aplicación y de base de datos (Tarea 5).
- [ ] Respaldos diarios cifrados, fuera del servidor, con restauración probada (Tarea 6).
- [ ] HTTPS con Caddy o Nginx, estáticos servidos directamente (Tarea 7).
- [ ] Vistas con actualización por polling o Gunicorn configurado para SSE (Tarea 8).
- [ ] Configuración por entorno y `check --deploy` sin advertencias críticas (Tarea 9).
- [ ] Sentry, `/healthz/` y monitor externo activos (Tarea 10).
- [ ] Pruebas y CI que verifican migraciones (Tarea 11).
- [ ] Despliegue con Docker Compose y script que respalda antes de migrar (Tarea 12).

# Escalabilidad del frontend y del backend, explicada para principiantes

## Qué es escalabilidad

Escalar es mantener el sistema rápido cuando crecen los usuarios o los datos. No siempre
significa «más servidores»: muchas veces significa **hacer menos trabajo por petición**.

Para Lari, el tamaño esperado es de unos **30 usuarios** y tráfico bajo. La prioridad no es
escalar a millones, sino no hacer cosas lentas que se noten con pocos usuarios.

## Frontend: la interfaz con HTMX

### Lo que ya ayuda

1. **No hay SPA.** El navegador no descarga un framework grande ni pide una API aparte: recibe
   HTML ya renderizado.
2. **HTMX pide solo fragmentos.** El selector de series no recarga la página entera.
3. **Paginación.** Los listados van por páginas; no se cargan miles de filas.
4. **Archivos estáticos con Caddy.** Caddy sirve `/static/` sin pasar por Django.

### Qué vigilar cuando crezca el uso

| Síntoma | Causa típica | Solución |
|---|---|---|
| Página lenta con muchas filas | La plantilla recorre relaciones y hace una consulta por fila (N+1) | `select_related`/`prefetch_related` en la vista |
| El navegador se traba | Demasiado HTML en un fragmento | Paginar y limitar el fragmento |
| Muchas conexiones abiertas | SSE de la bandeja del almacén | Gunicorn con `gthread` (ya configurado, 50 hilos por proceso) |
| Estáticos lentos | Sin caché en el navegador | Encabezados de caché y nombres con hash (los pone `collectstatic`) |

### Cómo se comprueba el N+1

Con `django_assert_num_queries` en una prueba:

```python
def test_listado_no_hace_consultas_por_fila(django_assert_num_queries, cliente):
    with django_assert_num_queries(3):
        cliente.get("/asignaciones/")
```

Si al añadir filas el número de consultas sube, hay un N+1.

## Backend: Django y Celery

### Lo que ya ayuda

1. **Monolito modular**: se despliega una sola aplicación, no veinte.
2. **Servicios separados del HTTP**: la lógica se puede ejecutar en una tarea o en una vista.
3. **Celery para lo lento**: correos y Excel no bloquean la petición del usuario.
4. **Colas separadas**: `correo` y `general`, para que un envío lento no frene lo demás.
5. **Gunicorn con hilos**: `gthread` permite atender SSE sin bloquear.

### Cómo crece el backend, en orden

1. **Medir antes de tocar.** Sin números no se sabe qué está lento.
2. **Más workers de Gunicorn.** Para 30 usuarios, 2 procesos y 50 hilos sobran.
3. **Más workers de Celery.** Se puede lanzar otro contenedor con `--concurrency`.
4. **Separar tareas por cola.** Ya está: correo y general.
5. **Caché** para consultas repetidas (ver `./cache.md`).
6. **Réplica de lectura** de PostgreSQL si las consultas pesan.
7. **Más de un servidor web** solo cuando haga falta. Entonces:
   - la sesión ya está en base de datos, así que funciona en varios servidores;
   - los archivos de `media/` deben pasar a almacenamiento compartido (S3 o similar);
   - Caddy reparte entre las instancias.

### La regla de oro

El servidor web **no guarda estado en memoria**: todo lo importante está en PostgreSQL, Redis o
`media/`. Por eso se puede reiniciar o duplicar sin perder datos.

## Qué NO hacer todavía

- Microservicios: añaden complejidad sin beneficio para 30 usuarios.
- Caché por reflejo: primero medir.
- Un balanceador dedicado: con un servidor no hace falta.
- WebSockets: SSE ya cubre la necesidad.

## Cómo saber que el sistema aguanta

- Un listado de 50 filas tarda menos de un segundo.
- La validación de disponibilidad responde en menos de un segundo.
- Con 30 pestañas abiertas, el servidor sigue respondiendo.
- El worker no acumula tareas viejas en la cola.

Para medirlo de forma repetible: `./pruebas-de-carga-k6.md`.

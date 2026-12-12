# Caché con Redis (AWS ElastiCache) — implementación real

Este documento explica qué es el caché que se implementó en Lari, qué se hizo, qué hace,
para qué sirve y cómo ayuda al sistema. Complementa (y actualiza) la propuesta anterior de
`trabajo final/cache.md`, que describía una idea pero no la implementación final.

---

## 1. Qué es una caché y para qué sirve

Una caché guarda temporalmente el resultado de una operación costosa (por ejemplo, una
consulta a la base de datos) para reutilizarlo sin repetir el trabajo. Es como dejar el
resultado de una cuenta en la pantalla en lugar de volver a calcularla cada vez.

En Lari se usa caché **de aplicación**: el resultado del listado de materiales se guarda en
Redis (AWS ElastiCache) durante un tiempo, de modo que las siguientes peticiones iguales no
vuelven a consultar PostgreSQL.

### Para qué sirve en este proyecto

- **Reducir carga en PostgreSQL**: el listado de materiales es una de las pantallas más
  usadas; con caché, muchas peticiones no llegan a la base de datos.
- **Responder más rápido**: leer una entrada de Redis es mucho más rápido que ejecutar una
  consulta SQL.
- **Aguantar picos de tráfico**: útil para las pruebas de carga con k6 y para el uso normal.
- **No romper la app si el caché falla**: la caché es opcional; si Redis cae, el sistema
  sigue funcionando consultando la base de datos.

---

## 2. Arquitectura

```
Navegador / k6
      │
      ▼
    Caddy (HTTPS)
      │
      ▼
  Django (gunicorn, contenedor web)
      │
      ├──► PostgreSQL  (fuente de verdad)
      │
      └──► Redis / AWS ElastiCache  (caché de aplicación)
```

Redis cumple **dos papeles separados** en Lari, y se usa una base lógica distinta para cada
uno para que no se mezclen:

| Uso | Base Redis | Variable de entorno |
|-----|-----------|---------------------|
| Broker/backend de Celery y notificaciones | `/0` | `REDIS_URL`, `CELERY_BROKER_URL`, `REDIS_NOTIFICACIONES_URL` |
| Caché de aplicación de Django | `/1` | `REDIS_CACHE_URL` |

Usar bases lógicas separadas evita que una operación de cola borre claves de caché (y
viceversa).

---

## 3. Qué se hizo (archivos modificados)

### 3.1 dependencia `django-redis`

- `requirements.in`: se agregó `django-redis>=5.4,<6.0`.
- `requirements.txt`: quedó `django-redis==5.4.0`.

`django-redis` es el cliente que conecta el framework de caché de Django con Redis.

### 3.2 Configuración del caché — `config/settings/base.py`

```python
CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": os.getenv("REDIS_CACHE_URL", "redis://localhost:6379/1"),
        "OPTIONS": {
            "CLIENT_CLASS": "django_redis.client.DefaultClient",
            # Si ElastiCache/Redis cae, la app sigue operando sin caché.
            "IGNORE_EXCEPTIONS": True,
        },
        "KEY_PREFIX": "lari",
    }
}
```

Qué hace cada pieza:

- **`BACKEND`**: usa Redis como backend de caché de Django mediante `django-redis`.
- **`LOCATION`**: lee la URL de Redis desde la variable de entorno `REDIS_CACHE_URL`. Si no
  existe, cae a `localhost` para no romper el desarrollo local.
- **`IGNORE_EXCEPTIONS: True`**: si el cluster de AWS no responde, Django ignora el error y
  continúa **sin caché** en lugar de lanzar una excepción al usuario.
- **`KEY_PREFIX: "lari"`**: prefija todas las claves para no chocar con otros programas que
  usen el mismo Redis.

### 3.3 Documentación de la variable — `.env.example`

Se documentó `REDIS_CACHE_URL` con el endpoint de ElastiCache, de modo que cualquiera que
clone el proyecto sepa qué variable configurar.

### 3.4 Cacheo del listado de materiales — `materiales/services.py`

El listado de materiales usa una caché de tipo **read-through** (lee del caché; si no está,
consulta la base y guarda el resultado):

- **`lista_materiales_cacheada(tenant_id, q="")`**: construye una clave única por tenant y
  búsqueda, intenta leer del caché y, si no existe, consulta la base, arma las filas y las
  guarda con `TIMEOUT_LISTA = 300` segundos.
- **`_version_lista()` / `invalidar_lista_materiales()`**: mantienen un contador de versión
  global. Al cambiar un material, se incrementa la versión y las claves antiguas dejan de
  usarse. Como el catálogo de materiales es **global** (igual para todos los tenants), una
  sola versión global invalida el listado de todos.

La clave tiene esta forma:

```
tenant:{tenant_id}:materiales:v{version}:q:{hash_de_la_busqueda}
```

Así, dos tenants distintos o dos búsquedas distintas nunca comparten una entrada.

### 3.5 Invalidación del caché al escribir

El caché se invalida automáticamente cuando cambia un material, llamando a
`invalidar_lista_materiales()` al final de:

| Servicio | Cuándo invalida |
|----------|-----------------|
| `crear_material` | alta de un material nuevo |
| `_reactivar_material` | reactivación de un material dado de baja |
| `actualizar_material` | edición de descripción, lote o tipo |
| `dar_de_baja_material` | baja lógica del material |

Sin esta invalidación, el listado seguiría mostrando datos viejos durante hasta 5 minutos.

### 3.6 Corrección relacionada: `tipo` es una propiedad, no una columna

El listado cachea filas con `.values(...)`. Antes se pedía `"tipo"`, pero en el modelo
`Material` **`tipo` es una propiedad de Python** (derivada de `es_seriado`), no una columna de
la base. Eso lanzaba:

```
FieldError: Cannot resolve keyword 'tipo' into field
```

La corrección: pedir la columna real `es_seriado` y construir `tipo` en Python:

```python
"tipo": "SERIADO" if d["es_seriado"] else "NO_SERIADO",
```

El resultado que recibe la plantilla es idéntico, pero la consulta es válida.

### 3.7 Pruebas de rendimiento — `tests/integration/test_material_rendimiento.py`

Los tests que detectan N+1 comparan el número de consultas SQL entre dos peticiones. Con el
caché, la primera petición consulta la base y la segunda se sirve del caché, así que los
conteos ya no eran comparables. Se ajustó el helper para medir **siempre con el caché frío**:

```python
def _contar_consultas(cliente, url, datos=None):
    cache.clear()  # se mide con caché frío para comparar el costo real en BD
    with CaptureQueriesContext(connection) as contexto:
        respuesta = cliente.get(url, datos or {})
    assert respuesta.status_code == 200
    return len(contexto)
```

Así el test sigue validando lo importante: que el número de consultas **no crezca** con la
cantidad de materiales.

---

## 4. Configuración en AWS (ElastiCache)

1. **Cluster creado**: ElastiCache para Redis, motor **Redis 7.10**, tipo `cache.r7g.large`.
2. **Endpoint principal** (ejemplo de este proyecto):

   ```
   clusterfg.cache-cluster.4ebv2.use2.cache.amazonaws.com:6379
   ```

3. **Security Group**: debe permitir entrada en el puerto **6379** desde la EC2 donde corre
   Django (o desde el security group de esa EC2).
4. **Variable de entorno** en el servidor (`.env` de la EC2):

   ```
   REDIS_CACHE_URL=redis://clusterfg.cache-cluster.4ebv2.use2.cache.amazonaws.com:6379/1
   ```

> Nota: el endpoint de ElastiCache solo resuelve **desde dentro de la VPC de AWS**. Desde una
> máquina local (Windows) dará `getaddrinfo failed`; eso es normal y no indica un error de
> configuración.

---

## 5. Cómo desplegar el cambio en la EC2

```bash
# 1. Traer los últimos cambios
cd ~/lari
git pull origin main

# 2. Instalar/actualizar dependencias (si no usas imagen Docker ya construida)
pip install -r requirements.txt

# 3. Editar el .env y apuntar REDIS_CACHE_URL al endpoint de ElastiCache
nano .env

# 4. Reiniciar el contenedor web para que lea la nueva variable (Docker Compose)
docker compose restart web

# 5. Verificar que el contenedor está sano
docker compose ps web
```

Si en lugar de Docker Compose usas systemd, reinicia el servicio correspondiente
(`sudo systemctl restart <servicio>`).

---

## 6. Cómo verificar que funciona

### 6.1 Desde la EC2, dentro del contenedor web

```bash
docker compose exec web python3 manage.py shell
```

Dentro del shell de Django:

```python
from django.core.cache import cache
cache.set("prueba_aws", "ok", 300)
print(cache.get("prueba_aws"))
```

Debe imprimir `ok`. Eso confirma que Django escribe y lee del ElastiCache de AWS.

### 6.2 Invalidación

1. Abre el listado de materiales (se cachea).
2. Crea o edita un material.
3. Recarga el listado: el cambio debe verse de inmediato (la versión se incrementó y la
   clave vieja ya no se usa).

### 6.3 Resiliencia

Si detienes el cluster de ElastiCache, la aplicación debe seguir respondiendo (sin caché)
gracias a `IGNORE_EXCEPTIONS: True`. Las peticiones serán algo más lentas, pero no fallarán.

---

## 7. Beneficios concretos

| Beneficio | Cómo se logra |
|-----------|---------------|
| Menos consultas a PostgreSQL | El listado igual no vuelve a consultar la base hasta que expire o se invalide |
| Respuestas más rápidas | Leer de Redis es más barato que ejecutar SQL con joins |
| Datos siempre frescos | Invalidación automática al crear/editar/dar de baja |
| Sin fugas entre tenants | La clave incluye `tenant_id`; el catálogo global usa una versión compartida |
| Tolerancia a fallos | Si Redis cae, la app sigue operando sin caché |
| Compatible con la CI | Las pruebas siguen validando que no haya N+1 |

---

## 8. Qué NO se cachea (por diseño)

- **Stock disponible** en operaciones que descuentan: se lee dentro de la transacción.
- **Permisos o sesión**: dependen del usuario y cambian con frecuencia.
- **`/healthz/`**: debe reflejar el estado real, nunca desde caché.
- **Respuestas `POST`**.
- **`/media/`**: se sirve desde Django tras verificar permisos.
- **Contraseñas, tokens ni secretos TOTP**: nunca se almacenan en caché.

---

## 9. Reglas de oro del caché en este proyecto

1. **La caché nunca es la fuente de verdad.** Si se pierde, el sistema debe seguir
   funcionando (por eso el `IGNORE_EXCEPTIONS`).
2. **La clave incluye el tenant** cuando el dato es por tenant. El catálogo de materiales es
   global, así que comparte una sola clave de versión (`materiales:version`), pero el listado
   cacheado sigue llevando `tenant_id` en su clave para no mezclar filas entre tenants.
3. **Todo dato cacheado tiene vencimiento e invalidación.** El listado usa `TIMEOUT_LISTA`
   (300 s) y se invalida al escribir.

---

## 10. Resolución de problemas

| Síntoma | Causa probable | Solución |
|---------|----------------|----------|
| `getaddrinfo failed` en local | El endpoint de ElastiCache solo resuelve dentro de la VPC | Probar desde la EC2, no desde tu PC |
| `ConnectionError` al escribir en caché | Security Group cerrado o endpoint mal escrito | Abrir puerto 6379 desde la EC2 y revisar `REDIS_CACHE_URL` |
| El listado muestra datos viejos | No se invalidó el caché | Verificar que la operación pase por los servicios (no por `Material.objects.create` directo) |
| La app falla si Redis no está | Falta `IGNORE_EXCEPTIONS` | Confirmar la opción en `CACHES` |
| Tests de N+1 fallan con `8 == 7` | La segunda petición usa caché | Medir con caché frío (ya implementado en el test) |

---

## 11. Próximos pasos (opcional)

- Cachear también el **detalle de material** si se comprueba que es una pantalla caliente.
- Ajustar `TIMEOUT_LISTA` según la frecuencia real de cambios del catálogo.
- Medir antes/después con k6 para cuantificar la mejora en `p(95)`.
- Añadir una prueba dedicada que confirme la invalidación con `LocMemCache`.

---

## Resumen en una frase

Se implementó una caché de aplicación sobre **AWS ElastiCache (Redis)** para el listado de
materiales de Lari, con lectura desde caché, invalidación automática al escribir y tolerancia
a fallos, reduciendo la carga de PostgreSQL y mejorando los tiempos de respuesta sin
comprometer el aislamiento entre tenants ni la corrección de los datos.

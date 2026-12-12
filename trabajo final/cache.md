# Implementación de caché, explicada para principiantes

## Qué es la caché

Una caché guarda el resultado de algo costoso para no repetirlo. Es como dejar la calculadora
con el resultado en pantalla en vez de volver a sumar.

Hay varios niveles:

| Nivel | Dónde | Qué guarda |
|---|---|---|
| Navegador | En el equipo del usuario | Imágenes, CSS, JS |
| CDN | En servidores intermedios | Archivos estáticos |
| Django | En Redis o memoria | Resultados de vistas o datos calculados |
| Base de datos | En PostgreSQL | Planes de consulta, páginas en memoria |

## Estado actual de Lari

- **Redis está en uso**, pero como *broker* de Celery y canal de notificaciones, no como caché.
- **No hay `CACHES` configurado** en `config/settings/base.py`.
- Los estáticos los sirve Caddy; `collectstatic` les pone nombres con hash, lo que ya permite
  cachearlos mucho tiempo.

Conclusión: **la caché de aplicación no está implementada**. Esta guía explica cómo hacerlo sin
romper el aislamiento entre tenants.

## Paso 1: caché de estáticos (lo más rentable y sencillo)

Los archivos de `static/` no cambian entre despliegues: su nombre lleva un hash. Caddy puede
decirle al navegador que los guarde un año. En el `Caddyfile`:

```
handle_path /static/* {
    root * /srv/static
    header Cache-Control "public, max-age=31536000, immutable"
    file_server
}
```

Verificación: la respuesta de `/static/css/auth.css` debe incluir
`Cache-Control: public, max-age=31536000, immutable`.

## Paso 2: caché de aplicación con Redis (propuesta)

Antes de activarla, decide **qué** se va a cachear. Regla: solo datos que:

- se leen mucho y cambian poco;
- se pueden recalcular sin riesgo;
- **incluyen el tenant en la clave**.

Configuración propuesta en `config/settings/base.py`:

```python
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": os.getenv("CACHE_URL", "redis://localhost:6379/1"),
        "TIMEOUT": 300,
    }
}
```

**Importante:** usa la base lógica `/1`, distinta de `/0` (broker y notificaciones). Si comparten
base, una operación de cola puede borrar claves de caché.

### Ejemplo: cachear un catálogo que cambia poco

```python
from django.core.cache import cache


def materiales_habilitados(tenant):
    clave = f"materiales-habilitados:{tenant.pk}:v1"
    datos = cache.get(clave)
    if datos is None:
        datos = list(
            Material.objects.filter(habilitaciones__tenant=tenant).values("id", "codigo", "nombre")
        )
        cache.set(clave, datos, timeout=300)
    return datos
```

Al cambiar los materiales del tenant, se invalida:

```python
cache.delete(f"materiales-habilitados:{tenant.pk}:v1")
```

## Las tres reglas que evitan desastres

1. **La caché nunca es la fuente de verdad.** Si se pierde, el sistema debe seguir funcionando.
2. **La clave lleva el tenant.** `stock:{tenant_id}:{material_id}`, nunca `stock:{material_id}`.
3. **Todo dato cacheado tiene vencimiento e invalidación.** Sin TTL, se queda obsoleto para
   siempre.

## Qué no cachear

- Stock disponible en una operación que descuenta: se lee dentro de la transacción.
- Permisos o sesión: dependen del usuario y cambian.
- `/healthz/`: debe reflejar el estado real.
- Respuestas con `POST`.
- Archivos de `/media/`: se sirven desde Django tras verificar permisos.

## Cómo medir si la caché ayuda

No se activa «porque suena bien». Antes y después:

1. Mide el tiempo de la página (por ejemplo con `curl -w "%{time_total}"`).
2. Activa la caché.
3. Vuelve a medir.
4. Si no mejora, quítala: una caché innecesaria añade fallos.

## Verificación

- `/static/` responde con `Cache-Control` largo.
- Si se activa la caché de aplicación: una segunda petición no ejecuta la consulta (se puede
  comprobar con `django_assert_num_queries`).
- Al cambiar un dato, la siguiente lectura lo refleja (invalidación).
- Dos tenants distintos nunca comparten una entrada de caché.

## Pendiente

- Decidir si se activa la caché de aplicación y para qué consultas concretas.
- Añadir `CACHE_URL` a `.env.ejemplo`.
- Escribir una prueba con `LocMemCache` que confirme la invalidación.

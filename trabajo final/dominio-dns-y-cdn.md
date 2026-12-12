# Dominio, subdominio, DNS y CDN, explicado para principiantes

## Los conceptos, con una analogía

- **Dominio:** el nombre de tu casa en internet, por ejemplo `tu-dominio.com`.
- **Subdominio:** una habitación de esa casa, por ejemplo `lari.tu-dominio.com`.
- **DNS:** la guía telefónica que traduce ese nombre a la IP del servidor.
- **CDN:** una red de copias del sitio repartidas por el mundo, para que cargue más rápido.

Lari usa `lari.tu-dominio.com`. El DNS lo resuelve a la IP de tu servidor y **Caddy** obtiene
el certificado HTTPS automáticamente.

## Estado actual

- Caddy termina HTTPS y sirve `/static/` (ver `Caddyfile`).
- **No hay CDN.** Todo sale del servidor.
- Para 30 usuarios en una región, la CDN no es necesaria al principio.

## Paso 1: crear el subdominio

En el panel donde compraste el dominio (o en Cloudflare, si lo usas como DNS):

| Tipo | Nombre | Valor | TTL |
|---|---|---|---|
| `A` | `lari` | IP del servidor | 300 (5 min) |

`A` significa «esta IP». Si el proveedor te da un nombre en vez de una IP, usa `CNAME`.

### Por qué TTL 300 al principio

TTL es cuánto tiempo guardan los servidores la respuesta. Un TTL bajo permite corregir rápido
si te equivocas. Cuando todo funcione, puedes subirlo a 3600 (1 hora).

## Paso 2: comprobar que el DNS funciona

Desde tu computadora:

```powershell
nslookup lari.tu-dominio.com
```

O con `dig`, si lo tienes:

```bash
dig +short lari.tu-dominio.com
```

Debe devolver **la IP de tu servidor**. Puede tardar de minutos a un par de horas. **No sigas
hasta que coincida.**

## Paso 3: HTTPS automático con Caddy

En el servidor, el `.env` debe tener:

```
LARI_DOMINIO=lari.tu-dominio.com
ALLOWED_HOSTS=lari.tu-dominio.com
CSRF_TRUSTED_ORIGINS=https://lari.tu-dominio.com
BASE_URL=https://lari.tu-dominio.com
```

Al arrancar, Caddy pide el certificado a Let's Encrypt y lo renueva solo. Requiere:

- que el DNS ya apunte al servidor;
- que los puertos 80 y 443 estén abiertos;
- que el dominio sea público (no uses `.local`).

Comprobar:

```bash
curl -s https://lari.tu-dominio.com/healthz/
```

## Paso 4 (opcional): poner una CDN delante

La opción más simple es **Cloudflare** en plan gratuito.

### 4.1 Configuración inicial

1. Crea una cuenta y añade tu dominio.
2. Cloudflare te dará dos **nameservers**. Cámbialos en tu registrador.
3. Espera a que Cloudflare confirme el dominio.

### 4.2 El registro DNS

Crea el mismo registro `A` dentro de Cloudflare. Verás una nube:

- **Nube gris (DNS only):** el tráfico va directo a tu servidor. **Empieza así.**
- **Nube naranja (proxied):** el tráfico pasa por Cloudflare (CDN).

### 4.3 Por qué empezar con la nube gris

Lari usa **SSE** para la bandeja del almacén. Algunos proxies cortan o almacenan conexiones
largas. Primero confirma que todo funciona directo; después prueba la nube naranja y verifica
que la bandeja sigue actualizándose.

### 4.4 Si activas la CDN

1. **SSL/TLS → Overview:** elige **Full (strict)**. Caddy ya tiene certificado válido.
2. **Caching → Cache Rules:** cachea solo `/static/*`. No cachees `/healthz/`, `/media/` ni
   páginas con sesión.
3. **Bypass cache** para `POST` y para todo lo que dependa del usuario.
4. Comprueba que el almacén recibe los cambios en tiempo real (SSE).

### 4.5 Qué gana y qué cuesta

| Gana | Cuesta |
|---|---|
| Estáticos más rápidos en otras regiones | Una pieza más que configurar |
| Protección básica ante abuso | Posibles problemas con SSE |
| HTTPS gestionado también | Dependes de un tercero |

Para un sistema interno en una sola región, la ganancia es pequeña.

## Errores comunes

| Síntoma | Causa | Solución |
|---|---|---|
| Caddy no obtiene certificado | DNS aún no apunta, o puerto 80 cerrado | Revisar DNS y firewall |
| `Bad Gateway` | `web` no está levantado | `docker compose ps` y `logs web` |
| Bucle de redirección | `SECURE_SSL_REDIRECT` sin proxy correcto | Revisar `X-Forwarded-Proto` |
| La bandeja no se actualiza con CDN | El proxy corta SSE | Volver a nube gris |
| `DisallowedHost` | Falta el dominio en `ALLOWED_HOSTS` | Añadirlo y reiniciar |

## Verificación

- `nslookup` devuelve la IP correcta.
- `https://lari.tu-dominio.com` muestra candado.
- `/healthz/` responde `200`.
- Si hay CDN, `/static/` responde con `cf-cache-status` y `/healthz/` **no** se cachea.

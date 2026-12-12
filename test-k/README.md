# Pruebas de carga con k6 (`test-k`)

Scripts listos para probar **Lari** en producción (`https://klids-man.store`) o en local (`http://localhost:8000`).

## 1. Requisitos
Tener instalado [k6](https://k6.io/docs/get-started/installation/) en tu PC (o en una segunda EC2):

```powershell
winget install k6 --source winget
```

## 2. Scripts incluidos

| Archivo | Qué prueba | Cuándo usarlo |
|---|---|---|
| `01-smoke-healthz.js` | `/healthz/` y `/login/` con 2 VUs (15 s) | Verificar que el dominio, HTTPS y Django responden bien |
| `02-carga-login-y-navegacion.js` | Login con CSRF + navegación autenticada (hasta 25 VUs) | Medir rendimiento en operación normal |
| `03-estres-spike.js` | Pico de tráfico hasta 60 VUs | Encontrar el límite de CPU/RAM de tu EC2 |

## 3. Cómo ejecutarlos

### Prueba rápida (smoke)
```powershell
k6 run test-k/01-smoke-healthz.js
```

### Prueba de carga con usuario real
Pasa tus credenciales por variables de entorno (no las guardes en el archivo):

```powershell
k6 run -e BASE_URL=https://klids-man.store -e TEST_EMAIL=tu-correo@gmail.com -e TEST_PASSWORD=tu_clave test-k/02-carga-login-y-navegacion.js
```

### Prueba de estrés (spike)
```powershell
k6 run -e BASE_URL=https://klids-man.store test-k/03-estres-spike.js
```

> **Tip:** Mientras corre la prueba, ejecuta `docker stats` en tu EC2 para ver en vivo el uso de CPU y memoria de `web`, `db`, `redis` y `caddy`.

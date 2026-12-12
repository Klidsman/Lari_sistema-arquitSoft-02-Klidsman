# Pruebas de carga con k6, explicadas para principiantes

## Qué es una prueba de carga

Es simular muchos usuarios a la vez para ver si el sistema aguanta. No se hace para «saber si es
rápido» en general, sino para responder preguntas concretas: ¿cuántos usuarios soporta? ¿qué
página se cae primero? ¿qué pasa si todos entran a la vez?

**k6** es una herramienta gratuita que escribe las pruebas en JavaScript y muestra resultados
claros.

## Advertencia antes de empezar

- **Nunca** ejecutes una prueba de carga contra producción con datos reales. Usa un entorno de
  pruebas o tu Docker local.
- Una prueba de carga mal configurada puede llenar la base o disparar correos. Usa un usuario y
  un tenant de prueba.

## Instalación

En Windows, con `winget`:

```powershell
winget install k6.k6
```

Alternativas: `choco install k6` o descargar el ejecutable desde `k6.io`. Comprueba:

```powershell
k6 version
```

## Tu primera prueba: comprobar que el sitio responde

Crea `pruebas-carga/smoke.js`:

```javascript
import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  vus: 1,
  duration: "10s",
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<1000"],
  },
};

export default function () {
  const res = http.get("https://lari.tu-dominio.com/healthz/");
  check(res, {
    "responde 200": (r) => r.status === 200,
    "base y redis ok": (r) => r.json("estado") === "ok",
  });
  sleep(1);
}
```

Ejecutar:

```powershell
k6 run pruebas-carga/smoke.js
```

Interpretación:

- `http_req_failed` debe ser menor al 1 %.
- `http_req_duration p(95)` es el tiempo que tarda el 95 % de las peticiones.
- Si un umbral (`threshold`) no se cumple, k6 termina con error.

## Prueba de carga: 30 usuarios simultáneos

```javascript
export const options = {
  stages: [
    { duration: "1m", target: 10 },
    { duration: "3m", target: 30 },
    { duration: "1m", target: 0 },
  ],
  thresholds: {
    http_req_failed: ["rate<0.02"],
    http_req_duration: ["p(95)<1500"],
  },
};
```

Esto sube de 0 a 10 usuarios, luego a 30, y baja. Sirve para el tamaño esperado del sistema.

## Probar páginas con login (avanzado)

Las páginas internas requieren sesión y token CSRF. El flujo es:

1. `GET /login/` y guardar la cookie y el token CSRF.
2. `POST /login/` con correo, contraseña y `csrfmiddlewaretoken`.
3. Usar la cookie de sesión en las siguientes peticiones.

No pegues credenciales reales en el script. Pásalas como variables de entorno:

```powershell
$env:LARI_USER="prueba@lari.local"; $env:LARI_PASS="clave-de-prueba"; k6 run pruebas-carga/login.js
```

En el script: `__ENV.LARI_USER` y `__ENV.LARI_PASS`. Aun así, es mejor crear un usuario solo para
pruebas.

## Qué escenarios conviene medir en Lari

| Escenario | Por qué |
|---|---|
| Listado de asignaciones con 50 filas | Es la pantalla más usada |
| Validación de disponibilidad (HTMX) | Se dispara al cambiar cantidades |
| Detalle de solicitud | Debe ser rápido y sin N+1 |
| `/healthz/` | Confirma que la infraestructura aguanta |
| Bandeja del almacén con SSE | Muchas conexiones abiertas |

## Cómo leer los resultados

- **p(95):** el 95 % de las peticiones tardó menos que ese valor. Es más útil que el promedio.
- **Errores 5xx:** el servidor falló. Mira `docker compose logs web`.
- **Tiempo alto con CPU baja:** probablemente espera de base de datos o N+1.
- **Errores al subir usuarios:** puede ser el límite de conexiones o de hilos.

## Integrarlo a la CI (opcional)

Las pruebas de carga no van en cada `push`: son lentas y ruidosas. Se ejecutan:

- manualmente antes de un despliegue importante;
- o una vez por semana, con un flujo programado (`schedule: cron`).

## Verificación

- `k6 run smoke.js` termina con los umbrales en verde.
- El resultado se guarda como referencia (tiempo, usuarios, errores).
- Repites la misma prueba después de un cambio y comparas.

## Pendiente

- Crear la carpeta `pruebas-carga/`.
- Elegir el entorno de pruebas y el usuario dedicado.
- Definir cifras objetivo reales (p95, errores) a partir de la primera medición.

# Arquitectura de alto y bajo nivel, explicada para principiantes

## La idea en una frase

Lari es **un solo programa de Django** (un "monolito") organizado por módulos, con una base de
datos PostgreSQL, un servidor de tareas en segundo plano (Celery) y Redis como intermediario de
mensajes. La interfaz es HTML normal mejorado con **HTMX**: el servidor devuelve trozos de
página, no JSON.

## Alto nivel: qué piezas existen

```
Usuario (navegador)
    │ HTTPS
    ▼
Caddy (TLS + estáticos)
    │ HTTP interno
    ▼
Gunicorn ──► Django (monolito modular) ──► PostgreSQL
                 │
                 ├──► MEDIA_ROOT (Excel y actas en disco)
                 └──► Redis (broker de Celery y notificaciones)
                          │
                          ▼
                     Celery worker ──► SMTP (Resend)
```

| Pieza | Qué hace | Dónde está en el repo |
|---|---|---|
| **Navegador + HTMX** | Pide fragmentos de página y los inserta sin recargar | `templates/`, `static/js/` |
| **Caddy** | Termina HTTPS y sirve `/static/` | `Caddyfile` |
| **Gunicorn** | Servidor que ejecuta Django | `gunicorn.conf.py` |
| **Django** | Reglas de negocio, vistas y formularios | `config/` y las apps |
| **PostgreSQL** | Datos, auditoría y estados | `config/settings/base.py` |
| **Redis** | Cola de Celery y canal de notificaciones | `config/settings/base.py` |
| **Celery worker** | Correos, Excel y tareas lentas | `acceso/tasks.py`, `asignaciones/tasks.py` |
| **MEDIA_ROOT** | Archivos Excel y actas | `media/` |

### Las decisiones importantes (ADR)

Las decisiones de arquitectura están documentadas en
`docs/01-analisis_de_sistema/07-decisiones_arquitectonicas.md`. Las que más afectan al código:

- **ADR-008:** sesión con cookie de Django, no JWT.
- **ADR-009:** la auditoría es un libro inmutable (solo se inserta).
- **ADR-011:** el envío al almacén usa un *outbox* transaccional (la solicitud y el correo se
  registran en la misma transacción).
- **ADR-015:** Python, Django, PostgreSQL, Celery con Redis, HTMX.
- **ADR-019:** un usuario por tenant, con un solo rol.

## Bajo nivel: cómo está organizado el código

### Las apps

Cada carpeta de la raíz es una app de Django con una responsabilidad:

| App | Responsabilidad |
|---|---|
| `tenants` | Tenants, regiones y almacenes |
| `acceso` | Usuarios, login, invitaciones y contraseñas |
| `auditoria` | Registro de cambios inmutable |
| `materiales` | Catálogo global de materiales |
| `tecnicos` | Técnicos de cada tenant |
| `series` | Series (materiales serializados) y su estado |
| `stock` | Stock general y stock por técnico |
| `stock_inicial` | Carga del stock inicial |
| `recojos` | Recojos de material |
| `asignaciones` | Solicitudes de asignación y envío al almacén |
| `traspasos` | Traspaso de material entre técnicos |
| `conciliaciones` | Conciliación de diferencias (histórica) |
| `logistica_inversa` | Devoluciones y bajas |
| `registro_materiales` | Consumo por orden |
| `reportes` | Cortes mensuales y exportaciones |

### La regla de oro: `services.py`

En cada app:

- `models.py` define las tablas.
- `services.py` contiene **las reglas de negocio**.
- `views.py` solo recibe la petición, llama al servicio y devuelve la página.
- `forms.py` valida los datos del formulario.
- `excel.py` genera o lee archivos Excel.

La regla está automatizada: `lint-imports` falla si un `services.py` importa una vista o un
formulario. Está configurado en `pyproject.toml`.

### El recorrido de una petición

Ejemplo: el técnico crea una solicitud de asignación.

1. El navegador envía un `POST` a `/asignaciones/nueva/`.
2. `asignaciones/views.py` comprueba el login y llama a `crear_borrador()` de
   `asignaciones/services.py`.
3. El servicio valida el técnico, el material y la disponibilidad, y escribe en una transacción:
   solicitud, líneas y auditoría.
4. La vista responde con una redirección al detalle.
5. HTMX, si la petición venía de un fragmento, reemplaza solo esa parte de la página.

### Multitenancy

Cada fila operativa lleva `tenant_id`. El tenant **nunca** se lee de un campo del formulario:
se deriva de `request.usuario` (la sesión). Además, PostgreSQL aplica RLS (Row Level Security)
como segunda barrera.

## Cómo se ve esto en el modelo C4

El repo tiene diagramas C4 en `docs/04-modelo-c4/`:

- **Nivel 1:** contexto (quién usa el sistema).
- **Nivel 2:** contenedores (navegador, Django, base de datos, worker).
- **Nivel 3:** componentes (apps y servicios).
- **Nivel 4:** código (modelos y servicios concretos).

## Lo que un principiante debe recordar

1. No hay microservicios: hay **un** programa con módulos.
2. La lógica **no** va en las vistas: va en `services.py`.
3. El tenant sale de la sesión, nunca del cliente.
4. Todo cambio se audita en la misma transacción.
5. Lo lento (correo, Excel) va a Celery, no a la petición del usuario.

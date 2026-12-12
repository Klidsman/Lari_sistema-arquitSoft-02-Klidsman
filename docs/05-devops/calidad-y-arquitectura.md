# Calidad y arquitectura: configuración añadida

Este documento explica qué se cambió para convertir en automáticas algunas reglas que antes
solo estaban escritas en `AGENTS.md`, y cómo se ejecutan. El alcance es de **herramientas y
configuración**, no de funcionalidad nueva.

## Resumen

| Cambio | Dónde | Para qué |
|---|---|---|
| Ruff (lint) | `pyproject.toml`, CI | Detectar imports sin uso, errores y estilo inseguro |
| Contratos de arquitectura | `pyproject.toml`, CI | Impedir que `services.py` dependa de vistas o formularios |
| Auditoría de dependencias | `requirements-dev.in`, CI | Fallar si una dependencia tiene una vulnerabilidad conocida |
| Cobertura ampliada | `pyproject.toml`, CI | Medir todas las apps, no solo `tenants`, `acceso` y `auditoria` |
| Hook local | `.pre-commit-config.yaml` | Ejecutar Ruff antes de cada commit |
| Limpieza de CI | `.github/workflows/ci.yml` | Quitar `TOTP_ENCRYPTION_KEY`, que ya no se usa |

## 1. Ruff

Se añadió a `pyproject.toml`:

```toml
[tool.ruff]
line-length = 120
target-version = "py312"
extend-exclude = [".venv", ".agents", "media", "staticfiles", "**/migrations/*"]

[tool.ruff.lint]
select = ["E4", "E7", "E9", "F", "I", "B", "UP", "DJ"]
ignore = ["E501", "E701", "E702", "E731", "E741"]

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["B007", "B017", "F841"]
```

Decisiones:

- **Migraciones excluidas**: se generan automáticamente y no se editan a mano.
- **`E501` ignorado**: hay 584 líneas largas preexistentes. Imponer 100 caracteres ahora
  obligaría a reformatear medio repositorio en el mismo cambio.
- **`E701`, `E702`, `E731`, `E741` ignorados**: son reglas de estilo que no afectan la
  corrección y el código existente las usa.
- **`tests/**`** ignora `F841` (variables creadas por su efecto en la base), `B017`
  (`pytest.raises(Exception)`) y `B007` (variables de bucle sin usar). Son patrones normales
  en pruebas.
- **`DJ001`** se mantiene activo. La única excepción es
  `SolicitudTraspaso.clave_idempotencia`, que lleva `# noqa: DJ001` porque `null=True`
  distingue "sin clave" de una cadena vacía.

### Qué se corrigió

Ruff encontró 79 problemas. Se arreglaron automáticamente 74 (imports desordenados, imports
sin uso, tuplas redundantes en `except`) y manualmente 5:

- `acceso/tasks.py`: `raise self.retry(exc=exc) from exc`.
- `conciliaciones/excel.py`: encadenar `FormatoInvalido` con la excepción original y
  `ColumnasFaltantes` con `from None`.
- `stock/services.py`: quitar `SolicitudAsignacion`, que no se usaba.
- `traspasos/models.py`: `# noqa: DJ001` documentado en `clave_idempotencia`.

El resultado es `ruff check .` en verde.

## 2. Contratos de arquitectura

Con **import-linter** se hace cumplir una regla de `AGENTS.md`: la lógica de negocio vive en
`services.py` y no depende de la capa web. El contrato está en `pyproject.toml`:

```toml
[[tool.importlinter.contracts]]
name = "Los servicios no dependen de la capa web"
type = "forbidden"
source_modules = [
    "acceso.services",
    # ...una entrada por app...
]
forbidden_modules = ["*.views", "*.forms"]
```

Si un `services.py` importa una vista o un formulario, `lint-imports` falla y el CI no deja
pasar el cambio. Hoy el contrato se cumple en todas las apps.

## 3. Auditoría de dependencias

`pip-audit` se añadió a `requirements-dev.in` y al CI:

```bash
pip-audit -r requirements.txt
```

En la ejecución actual no encontró vulnerabilidades conocidas. Si aparece una en el futuro,
el CI falla y obliga a actualizar el paquete.

## 4. Cobertura

`[tool.coverage.run]` solo medía `tenants`, `acceso` y `auditoria`. Ahora incluye las 15 apps
de negocio. El CI ejecuta:

```bash
python -m pytest -q --cov --cov-report=term-missing
```

**No se fijó `--cov-fail-under` todavía.** La suite local no pudo completarse en este equipo
(ver "Limitaciones"), así que no hay una cifra fiable. El siguiente paso es medirla en CI y
fijar un umbral que se pueda cumplir y subir poco a poco.

## 5. Hook local

`.pre-commit-config.yaml` ejecuta Ruff antes de cada commit:

```bash
pre-commit install
```

No se añadió `ruff format`: formatearía 219 archivos y mezclaría un cambio mecánico masivo con
el resto. Queda como deuda separada.

## 6. Cambios en el CI

En `.github/workflows/ci.yml`:

- Se eliminó `TOTP_ENCRYPTION_KEY`, herencia del 2FA retirado en `44bd7bb`.
- Se añadieron pasos `ruff check .`, `lint-imports` y `pip-audit -r requirements.txt`.
- Las pruebas ahora recogen cobertura.

El resto del CI no cambió: PostgreSQL 16, Redis 7, `check`, `makemigrations --check`,
`migrate` y `migrate --check`.

## 7. Cómo ejecutarlo en local

```powershell
.venv\Scripts\ruff check .
.venv\Scripts\lint-imports
.venv\Scripts\pip-audit -r requirements.txt
.venv\Scripts\python -m pytest -q --cov --cov-report=term-missing
```

Para actualizar el lock después de cambiar `requirements-dev.in`:

```powershell
.venv\Scripts\pip-compile --no-emit-index-url --no-emit-trusted-host requirements-dev.in
```

## Relación con `arquitectura-recomendaciones.md`

En la raíz del repositorio existe `arquitectura-recomendaciones.md`, un plan de 13 tareas de
infraestructura (correo, Redis, Celery, auditoría inmutable, respaldos, Caddy, SSE, Docker
Compose, monitoreo). Este cambio cubre **solo** su Tarea 11 (pruebas y CI) y su Tarea 13
(contratos de importación). Las demás tareas no se tocaron porque requieren decisiones o
credenciales que no están en el repositorio:

- proveedor de correo y dominio remitente;
- si se elimina SSE o se mantiene;
- si se adopta Docker Compose y Caddy;
- destino y cifrado de los respaldos;
- DSN de Sentry y monitor externo.

## Archivos tocados

- `pyproject.toml`: Ruff, cobertura y contratos de importación.
- `requirements-dev.in` y `requirements-dev.txt`: Ruff, import-linter, pip-audit y pre-commit.
- `.github/workflows/ci.yml`: lint, contratos, auditoría, cobertura y limpieza de TOTP.
- `.pre-commit-config.yaml`: hook de Ruff.
- `acceso/tasks.py`, `conciliaciones/excel.py`, `stock/services.py`,
  `traspasos/models.py`: correcciones puntuales de Ruff.
- Imports ordenados o sin uso en varias apps y pruebas.

## Segunda iteración: recomendaciones de `arquitectura-recomendaciones.md`

| Tarea | Estado | Dónde |
|---|---|---|
| 1. Correo transaccional | Comando de prueba implementado; envío real pendiente de credenciales | `acceso/management/commands/enviar_correo_prueba.py` |
| 2. Idempotencia del correo | Ya cubierta por el outbox `EnvioCorreo` (restricción única por intento y prueba existente) | `asignaciones/models.py` |
| 3. Redis | Sin `CACHES`; AOF y `noeviction` en Compose | `docker-compose.yml` |
| 4. Celery | `acks_late`, colas `correo`/`general`, espera exponencial con jitter | `config/settings/base.py`, `acceso/tasks.py` |
| 5. Auditoría inmutable | Ya existía en PostgreSQL (`REVOKE` + trigger); añadida guarda en el modelo | `auditoria/models.py` |
| 6. Respaldos | Script y procedimiento escritos; sin ejecutar | `scripts/respaldo.sh`, `docs/restauracion.md` |
| 7. Caddy | `Caddyfile` escrito; `/media/` no se expone | `Caddyfile`, `gunicorn.conf.py` |
| 8. SSE | Se mantiene SSE con gthread (decisión tomada) | `gunicorn.conf.py` |
| 9. Configuración | `check --deploy` sin advertencias; `.env.ejemplo` | `config/settings/prod.py`, `.env.ejemplo` |
| 10. Monitoreo | `/healthz/` y logs JSON probados; Sentry opcional por DSN | `config/health.py`, `config/logging_json.py` |
| 11. Pruebas y CI | Ruff, contratos, auditoría, cobertura y migraciones en CI | `.github/workflows/ci.yml` |
| 12. Docker Compose | Escrito; **sin ejecutar** (Docker no disponible) | `Dockerfile`, `docker-compose.yml`, `scripts/desplegar.sh` |

Resultado de la suite completa: **924 pruebas pasan**.

Corrección de una prueba previa: `test_exportar_conciliacion_global_y_tenant` dependía de la
fecha actual (la conciliación se creaba con `auto_now_add` y el filtro usaba noviembre de 2026).
Ahora fija la fecha de carga dentro del mes exportado.

## Limitaciones y siguientes pasos

- **Verificado en Docker Desktop**: Compose, migraciones, Caddy, `/healthz/`, worker, respaldo
  cifrado y restauración en base nueva. Ver `docs/restauracion.md`, sección 5.
- **Pendiente en la VM real**: certificado TLS con DNS público, `rclone` y cron del respaldo.
- **Correo real**: falta el dominio verificado (SPF, DKIM, DMARC) y las credenciales de Resend.
- **Sentry**: falta el DSN.
- **Umbral de cobertura**: medir en CI y fijar un mínimo.
- **`ruff format`**: pendiente como cambio mecánico aparte.
- **Multitenancy**: falta una prueba automática de arquitectura sobre `tenant` y `request.usuario`.

## Limitaciones previas (ya resueltas)

- La suite local daba 860 errores de conexión: resuelto; en la última ejecución todo pasa.

- **Pruebas locales**: la ejecución completa terminó con 860 errores de conexión a
  PostgreSQL de pruebas (`django.db.utils.OperationalError`). No es un fallo de estos
  cambios: el CI levanta su propio PostgreSQL. Hay que revisar `DATABASE_URL` /
  `TEST_DATABASE_NAME` en `.env` antes de usar la suite local como referencia.
- **Umbral de cobertura**: fijarlo tras la primera medición completa en CI.
- **`ruff format`**: decidir si se adopta y aplicarlo en un commit exclusivamente mecánico.
- **Multitenancy**: falta una prueba automática que verifique que todo modelo con datos de
  tenant tiene `tenant` y que las vistas usan `request.usuario`. Es la siguiente regla de
  arquitectura que conviene automatizar.
- **CSP y logging estructurado**: pendientes para el despliegue real.

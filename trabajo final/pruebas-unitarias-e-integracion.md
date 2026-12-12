# Pruebas unitarias y de integración, explicadas para principiantes

## Para qué sirven

Una prueba automatizada es un pequeño programa que comprueba que otro programa hace lo que
promete. Se ejecuta en segundos y avisa cuando un cambio rompe algo.

En Lari hay **tres niveles**:

| Nivel | Qué prueba | Carpeta | Velocidad |
|---|---|---|---|
| **Unitaria** | Una función o servicio aislado | `tests/unit/` | Muy rápida |
| **Integración** | Varias piezas juntas: servicio + base de datos | `tests/integration/` | Media |
| **Contrato** | Lo que ve el exterior: rutas, códigos HTTP, permisos | `tests/contract/` | Media |

Hoy hay **26 archivos** de pruebas unitarias, **88** de integración y **51** de contrato.

## Cómo están configuradas

En `pyproject.toml`:

```toml
[tool.pytest.ini_options]
DJANGO_SETTINGS_MODULE = "config.settings.test"
testpaths = ["tests"]
markers = ["postgresql: requiere una base PostgreSQL real (sin SQLite)"]
```

Las pruebas usan **PostgreSQL de verdad**, nunca SQLite. Las *fixtures* compartidas están en
`conftest.py` (raíz y `tests/`): crean tenants, usuarios, técnicos y materiales reutilizables.

`config/settings/test.py` activa:

- `EMAIL_BACKEND = locmem` (los correos van a memoria, no salen);
- `CELERY_TASK_ALWAYS_EAGER = True` (las tareas se ejecutan en el acto, sin worker);
- un *hasher* de contraseñas rápido.

## Cómo ejecutar las pruebas

Con el entorno virtual activo:

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m pytest tests/unit
.\.venv\Scripts\python.exe -m pytest tests/integration/test_asignacion_excel.py
.\.venv\Scripts\python.exe -m pytest -k "stock and confirmacion"
```

Con cobertura (qué porcentaje del código se ejecutó):

```powershell
.\.venv\Scripts\python.exe -m pytest --cov --cov-report=term-missing
```

## Escribir una prueba unitaria: ejemplo real

Supongamos que queremos probar el cálculo de la espera de reintento de correo.

```python
# tests/unit/test_correo_reintentos.py
from acceso.tasks import ESPERA_MAXIMA_REINTENTO, calcular_espera_reintento


def test_espera_crece_de_forma_exponencial_con_jitter_acotado():
    for reintento in range(3):
        espera = calcular_espera_reintento(reintento)
        base = 60 * 2**reintento
        assert base <= espera <= base + 15
```

No toca base de datos, así que no lleva ningún *marker*.

## Escribir una prueba de integración: ejemplo

Necesita base de datos, por eso lleva `@pytest.mark.django_db`:

```python
import pytest

from auditoria.models import AuditoriaInmutable, RegistroCambio


@pytest.mark.django_db
def test_delete_falla_sin_tocar_la_base(registro):
    with pytest.raises(AuditoriaInmutable):
        registro.delete()

    assert RegistroCambio.objects.filter(pk=registro.pk).exists()
```

La *fixture* `registro` se define en el mismo archivo o en `conftest.py`.

## Escribir una prueba de contrato: ejemplo

Comprueba lo que ve un navegador o un monitor:

```python
@pytest.mark.django_db
def test_healthz_responde_503_si_redis_no_responde(client, monkeypatch):
    monkeypatch.setattr(health, "comprobar_redis", lambda: False)

    respuesta = client.get("/healthz/")

    assert respuesta.status_code == 503
```

## Reglas para que una prueba sea buena

1. **Un motivo para fallar.** Si falla, el nombre debe decir qué se rompió.
2. **Nombre descriptivo en español:** `test_cantidad_excede_disponible_se_rechaza`.
3. **Datos propios.** No dependas de lo que dejó otra prueba.
4. **Sin fechas reales.** Usa fechas fijas; una prueba que depende del día de hoy se rompe sola
   al cambiar de mes (nos pasó con `test_exportar_conciliacion_global_y_tenant`).
5. **Sin red ni correo real.** Usa `locmem` y `monkeypatch`.
6. **Comprueba el mensaje exacto** cuando la spec lo exige.
7. **Una prueba por criterio de aceptación**, como mínimo.

## Errores que verás y cómo se arreglan

| Error | Significa | Solución |
|---|---|---|
| `django.db.utils.OperationalError` | No hay PostgreSQL o la URL está mal | Revisa `DATABASE_URL` y el servicio de base |
| `fixture 'x' not found` | La fixture no existe o no se importa | Definirla en `conftest.py` |
| `Database access not allowed` | Falta `@pytest.mark.django_db` | Añadir el marker |
| Prueba que pasa sola y falla en la suite | Depende de datos o del orden | Aislar los datos |
| `assert None == 'TEN-001'` | El filtro no encontró el registro | Revisar fechas y filtros |

## Cobertura

`pytest-cov` mide qué líneas se ejecutaron. Se configuró para las 15 apps. Todavía no hay umbral
mínimo: primero se mide en CI y luego se fija uno que se pueda cumplir y subir poco a poco.

## Qué no cubren estas pruebas

No prueban el navegador real ni el recorrido completo del usuario. Para eso están las pruebas
End to End, en `./pruebas-end-to-end.md`.

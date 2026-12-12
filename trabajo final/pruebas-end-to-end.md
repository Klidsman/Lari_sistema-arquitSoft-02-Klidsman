# Pruebas End to End (E2E) con Playwright

## Qué es una prueba E2E

Una prueba **End to End** (de extremo a extremo) abre un navegador real, hace clic como un
usuario y comprueba que el resultado se ve en pantalla. Recorre el sistema completo: navegador,
HTMX, Django, PostgreSQL y archivos.

Es distinto de una prueba de integración, que llama al código sin navegador. La E2E detecta
problemas que las otras no ven: JavaScript roto, un formulario que no envía, un botón tapado.

## Estado actual: no hay E2E

En el repositorio **no existe** una suite E2E. Las pruebas actuales son unitarias, de
integración y de contrato (ver `./pruebas-unitarias-e-integracion.md`).

Esta guía explica cómo implementarla desde cero. Nada de lo que sigue está instalado todavía.

## Qué herramienta usar

Se recomienda **Playwright con Python**, porque:

- usa el mismo lenguaje que el resto del proyecto;
- maneja bien HTMX y las esperas dinámicas;
- permite probar Chromium, Firefox y WebKit;
- se integra con `pytest`.

## Instalación paso a paso

1. Añadir la dependencia a `requirements-dev.in`:

   ```
   playwright>=1.50,<2.0
   pytest-playwright>=0.6,<1.0
   ```

2. Reinstalar el entorno:

   ```powershell
   .\.venv\Scripts\pip.exe install -r requirements-dev.txt
   ```

3. Descargar el navegador (solo la primera vez):

   ```powershell
   .\.venv\Scripts\python.exe -m playwright install chromium
   ```

## Configuración

Crear `tests/e2e/conftest.py` con una URL base y un usuario de prueba. La suite debe correr
contra un servidor real (`live_server` de pytest-django) o contra un entorno de pruebas.

```python
import pytest
from django.contrib.auth import get_user_model

from acceso.models import Rol
from tenants.models import Tenant


@pytest.fixture
def servidor_en_vivo(live_server):
    return live_server.url


@pytest.fixture
def usuario_e2e(db):
    tenant = Tenant.objects.create(codigo="E2E-001", nombre="Tenant E2E")
    return get_user_model().objects.create_user(
        email="e2e@lari.local",
        password="clave-de-prueba",
        rol=Rol.USUARIO_TENANT,
        tenant=tenant,
    )
```

## Primera prueba: el usuario entra y ve su inicio

```python
# tests/e2e/test_acceso_e2e.py
from playwright.sync_api import expect


def test_login_y_pantalla_inicial(page, servidor_en_vivo, usuario_e2e):
    page.goto(f"{servidor_en_vivo}/login/")
    page.get_by_label("Correo").fill("e2e@lari.local")
    page.get_by_label("Contraseña").fill("clave-de-prueba")
    page.get_by_role("button", name="Entrar").click()

    expect(page).to_have_url(f"{servidor_en_vivo}/")
    expect(page.get_by_text("Inicio")).to_be_visible()
```

Nota: los textos `"Correo"`, `"Contraseña"` y `"Entrar"` deben coincidir con los de las
plantillas reales. Si cambian, la prueba falla y hay que actualizarla.

## Segunda prueba: crear una solicitud con HTMX

HTMX actualiza partes de la página sin recargar. Playwright espera automáticamente a que el
contenido nuevo aparezca:

```python
def test_crear_borrador_de_asignacion(page, servidor_en_vivo, usuario_e2e):
    page.goto(f"{servidor_en_vivo}/asignaciones/nueva/")
    page.get_by_label("Técnico").select_option(label="Técnico E2E")
    page.get_by_role("button", name="Guardar borrador").click()

    expect(page.get_by_text("Borrador")).to_be_visible()
```

## Ejecutar

```powershell
.\.venv\Scripts\python.exe -m pytest tests/e2e -q
.\.venv\Scripts\python.exe -m pytest tests/e2e --headed   # ver el navegador
```

## Buenas prácticas

1. **Pocas y valiosas.** La E2E es lenta y frágil. Cubre los flujos críticos: login, alta de
   solicitud, envío al almacén, confirmación de stock.
2. **Selectores estables.** Prefiere `get_by_role`, `get_by_label` y `data-testid` antes que
   textos que cambian.
3. **Sin esperas fijas.** No uses `sleep`; Playwright ya espera.
4. **Datos propios.** Cada prueba crea su tenant y su usuario.
5. **Nunca contra producción.** Usa un entorno de pruebas con su propia base.
6. **En CI**, con un solo navegador al principio (Chromium) para que sea rápido.

## Agregar E2E a la CI (cuando exista)

En `.github/workflows/ci.yml`, después de las pruebas:

```yaml
- name: Instalar navegador
  run: python -m playwright install --with-deps chromium

- name: Pruebas E2E
  run: python -m pytest tests/e2e -q
```

## Verificación

- `tests/e2e/` existe y tiene al menos el flujo de login.
- La prueba pasa en local contra el `live_server`.
- La prueba falla si se rompe el formulario (compruébalo a propósito una vez).

## Pendiente

- Elegir los flujos críticos exactos y escribirlos en la spec.
- Añadir la dependencia y la carpeta `tests/e2e/`.
- Decidir si la E2E corre en cada `push` o solo antes de desplegar.

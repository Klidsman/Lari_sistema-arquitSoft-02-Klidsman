# CI/CD: integración y entrega continua, explicado para principiantes

## Qué es y para qué sirve

**CI** (integración continua) significa que cada vez que alguien sube cambios a GitHub, un robot
los revisa automáticamente: instala el proyecto, comprueba el estilo, aplica las migraciones y
ejecuta las pruebas. Si algo falla, te avisa antes de que el error llegue a producción.

**CD** (entrega continua) significa que ese mismo robot —o un comando— deja la aplicación
lista para desplegar en el servidor.

En este proyecto la CI ya existe y funciona en `.github/workflows/ci.yml`. La CD todavía es
manual: se ejecuta `scripts/desplegar.sh` en el servidor (ver
`docs/05-devops/despliegue-para-principiantes.md`).

## Cómo funciona hoy

Cada vez que hay un `push` a `main`, `especificaciones` o `CI`, o cuando se abre un *pull
request*, GitHub levanta un servidor temporal con:

- **PostgreSQL 16** y **Redis 7** como servicios;
- Python 3.12 con las dependencias de `requirements-dev.txt`.

Y ejecuta, en orden:

| Paso | Qué comprueba | Si falla significa |
|---|---|---|
| `ruff check .` | Estilo e imports | Hay código mal formado |
| `lint-imports` | Que `services.py` no importe vistas ni formularios | Se rompió la arquitectura por capas |
| `pip-audit -r requirements.txt` | Vulnerabilidades conocidas en dependencias | Hay que actualizar un paquete |
| `manage.py check` | Configuración de Django | Un *setting* está mal |
| `makemigrations --check` | Migraciones olvidadas | Cambiaste un modelo y no creaste la migración |
| `migrate` + `migrate --check` | Que la base aplique las migraciones | Una migración está rota o falta |
| `pytest --cov` | Pruebas y cobertura | Alguna prueba falla |

El resultado se ve en la pestaña **Actions** del repositorio, con un ✅ o una ❌.

## Cómo leer un fallo (paso a paso)

1. Entra al repositorio en GitHub y pulsa **Actions**.
2. Elige la ejecución marcada en rojo.
3. Pulsa el paso en rojo. Lee las últimas líneas: suelen decir el archivo y la línea exactos.
4. Reproduce el fallo en tu equipo con el mismo comando, por ejemplo:

   ```powershell
   .venv\Scripts\ruff check .
   .venv\Scripts\python -m pytest -q
   ```

5. Corrige, haz `commit` y `push`. La CI se vuelve a ejecutar sola.

## Cómo crear el repositorio y activar la CI

1. Crear el repositorio en GitHub (puede ser privado).
2. Subir el código (ver `./github-codigo-y-base-de-datos.md`).
3. Abrir **Settings → Actions → General** y comprobar que las acciones están permitidas.
4. Hacer un `push`. En **Actions** debe aparecer la ejecución "CI".

No hay que configurar secretos para la CI actual: usa una base y un Redis temporales del propio
robot, con credenciales de prueba escritas en el archivo del flujo. Nunca uses secretos reales ahí.

## Proteger la rama principal

Para que nadie suba código que rompe la CI:

1. **Settings → Branches → Add branch protection rule**.
2. Rama: `main`.
3. Marca **Require status checks to pass before merging** y elige el check `Django + PostgreSQL + Redis`.
4. Guarda.

Desde ese momento, un *pull request* no se puede fusionar si la CI está en rojo.

## CD: llevar la CI al servidor (propuesta)

Hoy el despliegue es manual. El siguiente paso natural es que GitHub Actions despliegue al
servidor cuando la CI pasa en `main`. Requiere:

1. Una **clave SSH** dedicada al despliegue.
2. Guardar en **Settings → Secrets and variables → Actions**:
   - `SSH_HOST`: IP o dominio del servidor;
   - `SSH_USER`: `lari`;
   - `SSH_KEY`: la clave privada;
   - `SSH_KNOWN_HOSTS`: salida de `ssh-keyscan tu-servidor`.
3. Un flujo `.github/workflows/desplegar.yml` que, tras la CI, ejecute por SSH:

   ```bash
   cd /home/lari/lari && git pull && ./scripts/desplegar.sh
   ```

**Advertencia:** esto no está implementado ni probado. Antes de activarlo, decide si quieres
despliegue automático en cada `push` o solo manual desde **Actions → Run workflow** (más seguro
para un sistema interno). Si lo implementamos, la recomendación es la opción manual al principio.

## Verificación

- En **Actions**, la ejecución más reciente está en verde.
- En local, estos tres comandos pasan:

  ```powershell
  .venv\Scripts\ruff check .
  .venv\Scripts\lint-imports
  .venv\Scripts\python -m pytest -q
  ```

## Pendiente

- Fijar un umbral de cobertura (`--cov-fail-under`) cuando se conozca la cifra en CI.
- Decidir si se adopta el despliegue automático desde GitHub Actions.

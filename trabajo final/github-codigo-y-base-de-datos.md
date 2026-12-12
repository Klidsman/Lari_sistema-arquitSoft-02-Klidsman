# Código y base de datos en GitHub, explicado para principiantes

## La idea principal

En GitHub va el **código fuente**. La **base de datos no va en GitHub**: son datos privados que
cambian a cada minuto y pueden contener información de clientes. Lo que sí va en GitHub es la
**forma** de la base de datos: las migraciones.

```
GitHub  ──►  código + migraciones (la "receta")
Servidor ──►  base de datos (el "pastel" ya hecho)
Respaldo ──►  copia de seguridad fuera de GitHub
```

## Paso 1: crear el repositorio

1. Entra a `github.com`, pulsa **New repository**.
2. Nombre: `lari`.
3. Visibilidad: **Private** mientras el proyecto no sea público.
4. No marques «Add a README»: ya existe uno.
5. Pulsa **Create repository**.

## Paso 2: subir el código desde tu computadora

En la carpeta del proyecto:

```powershell
git init
git add .
git commit -m "chore: version inicial"
git branch -M main
git remote add origin https://github.com/TU-USUARIO/lari.git
git push -u origin main
```

Si te pide autenticación, usa un **token personal** (GitHub → Settings → Developer settings →
Personal access tokens) en lugar de tu contraseña.

### Antes de subir: comprobar que no hay secretos

El archivo `.gitignore` ya excluye `.env` y `.env.*`. Comprueba que no se cuela nada:

```powershell
git status --short
```

**Nunca** debe aparecer `.env`, `media/`, `staticfiles/`, `.venv/` ni `*.dump`.

Si subiste un secreto por error:

1. Cámbialo inmediatamente (SECRET_KEY, contraseña de base, API key).
2. Bórralo del historial con `git filter-repo` o pide ayuda.
3. No basta con borrarlo en un commit nuevo: queda en el historial.

## Paso 3: trabajar con ramas

Nunca trabajes directamente en `main`. Flujo sencillo:

```powershell
git checkout -b feat/descripcion-corta
# ... cambios ...
git add .
git commit -m "feat(acceso): describir el cambio"
git push -u origin feat/descripcion-corta
```

En GitHub, abre un **Pull Request** hacia `main`. La CI se ejecuta sola. Si está en verde y
alguien lo revisa, se fusiona.

Convención de mensajes usada en el proyecto:

| Prefijo | Cuándo |
|---|---|
| `feat(...)` | Funcionalidad nueva |
| `fix(...)` | Corrección de error |
| `test(...)` | Solo pruebas |
| `docs(...)` | Solo documentación |
| `chore(...)` | Configuración, dependencias |

## Paso 4: proteger `main`

1. **Settings → Branches → Add rule**.
2. Rama `main`.
3. Activa **Require status checks to pass** y elige el check de CI.
4. Activa **Require a pull request before merging**.

Así nadie rompe `main` sin que la CI lo detecte.

## Paso 5: la base de datos y GitHub

### Qué NO subir

- Volcados (`*.dump`, `*.sql`): contienen datos reales.
- El archivo `.env`: contiene contraseñas.
- La carpeta `media/`: contiene Excel y actas de clientes.

### Qué SÍ subir

- **Migraciones** (`app/migrations/*.py`): son el historial de cambios de la base.
- **Datos de ejemplo mínimos** si hacen falta para desarrollo (nunca datos reales).
- **Documentación del esquema** (`data-model.md` de cada funcionalidad).

### Cómo se reconstruye la base en otro equipo

```powershell
.\.venv\Scripts\python.exe manage.py migrate
```

Eso crea todas las tablas en el orden correcto. No hace falta copiar la base.

### Y los respaldos, ¿dónde van?

A un almacenamiento externo (Backblaze B2, Cloudflare R2, Google Drive), **no a GitHub**.
Procedimiento en `docs/restauracion.md`. Los respaldos se cifran antes de salir del servidor.

## Paso 6: secretos y configuración

- **Local:** `.env` (ignorado por Git).
- **Servidor:** `.env` en la VM (nunca en Git).
- **GitHub Actions:** **Settings → Secrets and variables → Actions** para claves de despliegue.

No hay secretos en el repositorio. El archivo `.env.ejemplo` solo tiene nombres y valores vacíos.

## Paso 7: versiones y despliegue

Cuando el sistema esté estable:

```powershell
git tag -a v1.0.0 -m "Primera versión en producción"
git push origin v1.0.0
```

En el servidor, el despliegue normal es:

```bash
git pull
./scripts/desplegar.sh
```

Así el servidor siempre tiene exactamente lo que está en GitHub.

## Comprobación final

- `git status` no muestra `.env` ni datos.
- GitHub tiene el código y las migraciones.
- La CI está en verde en `main`.
- `main` está protegida.
- Los respaldos están fuera de GitHub y cifrados.

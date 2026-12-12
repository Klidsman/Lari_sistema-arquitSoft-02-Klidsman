# Sistema de despacho por mensajería interna y conciliación de stcok para el control de materiales en subcontratistas de Lari contratistas
# Nombre:
CASTAÑEDA MALLQUI, Klidsman Junior

# Descripción
Sistema web de control de inventario y custodia de equipos de telecomunicaciones para una empresa subcontratista que opera con una contrata principal. Permite gestionar el almacén central, despachar equipos y materiales a las cuadrillas de técnicos, y conciliar diariamente lo asignado contra lo reportado como instalado.

# Curso:

Arquitectura de Software

## Puesta en marcha

Requisitos: Python 3.12+, PostgreSQL 16+ y Redis.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

# PostgreSQL y Redis (ejemplo con Docker)
docker run --name lari-postgres -e POSTGRES_USER=lari_app `
  -e POSTGRES_PASSWORD=lari_app -e POSTGRES_DB=lari -p 5434:5432 -d postgres:16
docker run --name lari-redis -p 6379:6379 -d redis:7
```

Crea `.env` con, al menos:

```text
SECRET_KEY=cambia-esta-clave
DEBUG=True
DATABASE_URL=postgresql://lari_app:lari_app@localhost:5434/lari
REDIS_URL=redis://localhost:6379/0
BASE_URL=http://localhost:8000
```

Aplica migraciones y crea la primera cuenta administradora:

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py crear_admin_plataforma --email admin@lari.local
.\.venv\Scripts\python.exe manage.py runserver
.\.venv\Scripts\celery.exe -A config worker -l info
```

El comando imprime la URL `/invitacion/<token>/` para definir la contraseña. No se crea
superusuario de Django.

## Pruebas

Las pruebas usan PostgreSQL (nunca SQLite):

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m pytest --cov=tenants --cov=acceso --cov=auditoria
```

Para más detalle del flujo y los escenarios manuales consulta
`05-especificaciones/001-tenants-y-acceso/quickstart.md`.

## Documentación del proyecto

Guías explicadas para principiantes:

| Tema | Archivo |
|---|---|
| Desplegar en un servidor | `docs/05-devops/despliegue-para-principiantes.md` |
| CI/CD | `trabajo final/cicd.md` |
| Dominio, DNS y CDN | `trabajo final/dominio-dns-y-cdn.md` |
| Código y base de datos en GitHub | `trabajo final/github-codigo-y-base-de-datos.md` |
| Arquitectura de alto y bajo nivel | `trabajo final/arquitectura-alto-y-bajo-nivel.md` |
| Interfaz y experiencia de usuario | `trabajo final/interfaz-y-experiencia-de-usuario.md` |
| Escalabilidad de frontend y backend | `trabajo final/escalabilidad-frontend-y-backend.md` |
| Escalabilidad de la base de datos | `trabajo final/escalabilidad-base-de-datos.md` |
| Desarrollo basado en SDD | `trabajo final/desarrollo-basado-en-sdd.md` |
| Pruebas unitarias e integración | `trabajo final/pruebas-unitarias-e-integracion.md` |
| Pruebas End to End | `trabajo final/pruebas-end-to-end.md` |
| Caché | `trabajo final/cache.md` |
| Pruebas de carga con k6 | `trabajo final/pruebas-de-carga-k6.md` |
| Respaldos y restauración | `docs/restauracion.md` |
| Calidad y arquitectura | `docs/05-devops/calidad-y-arquitectura.md` |

## Producción

Despliegue en una VM con Docker Compose (Caddy, Gunicorn, Celery, PostgreSQL y Redis):

```bash
cp .env.ejemplo .env          # completar SECRET_KEY, dominio, base, correo y respaldos
./scripts/desplegar.sh        # respalda, construye, migra y levanta los servicios
```

Comprobación de salud: `GET /healthz/` responde `200` si la base de datos y Redis responden,
y `503` si alguno falla.

Guía paso a paso para principiantes (servidor, dominio, correo, respaldos):
`docs/05-devops/despliegue-para-principiantes.md`.

Respaldos, restauración y verificación del correo: `docs/restauracion.md`.
Decisiones de calidad y arquitectura: `docs/05-devops/calidad-y-arquitectura.md`.
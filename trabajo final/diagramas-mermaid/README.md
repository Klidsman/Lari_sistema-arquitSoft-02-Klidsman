# Diagramas Mermaid

Diagramas de casos de uso y de base de datos del sistema Lari, en formato Mermaid (`.mmd`).

## Cómo verlos

Tienes tres opciones:

1. **Mermaid Live Editor** (la más rápida): abre <https://mermaid.live>, pega el contenido de un
   archivo `.mmd` y verás el diagrama. Puedes exportarlo a PNG o SVG.
2. **Visual Studio Code**: instala la extensión *Markdown Preview Mermaid Support* y pega el
   bloque dentro de un archivo `.md`:

   ````markdown
   ```mermaid
   erDiagram
     ...
   ```
   ````
3. **GitHub**: pega el bloque con ```` ```mermaid ```` en un `.md`. GitHub lo renderiza solo.

> Mermaid **no tiene un tipo nativo de diagrama de casos de uso UML**. Los casos de uso se
> representan con `flowchart`, usando actores y óvalos. Es la aproximación estándar y se lee
> igual; no es un diagrama UML formal.

## Casos de uso

| Archivo | Qué muestra |
|---|---|
| `casos-uso-general.mmd` | Los tres actores y los módulos principales del sistema |
| `casos-uso-admin.mmd` | Lo que puede hacer el Administrador de plataforma |
| `casos-uso-tenant.mmd` | Lo que puede hacer la cuenta del tenant |
| `casos-uso-almacen.mmd` | Lo que puede hacer el Responsable de almacén |

Los actores son los de ADR-019: Administrador de plataforma, cuenta del tenant y Responsable de
almacén. La cuenta del tenant concentra todas las funciones de su propio tenant; no hay
subcuentas.

## Base de datos

El esquema completo tiene más de 30 tablas. Para que sea legible, se dividió por dominio:

| Archivo | Dominio |
|---|---|
| `er-acceso-tenants.mmd` | Región, almacén, tenant, usuario, invitación y auditoría |
| `er-catalogo-stock.mmd` | Materiales, técnicos, series, stock y recojos |
| `er-asignaciones-traspasos.mmd` | Solicitudes de asignación, envíos y traspasos |
| `er-conciliaciones-logistica.mmd` | Conciliaciones, devoluciones y bajas |
| `er-registro-reportes.mmd` | Registro de materiales, cierres y cortes mensuales |

Notas:

- `PK` = clave primaria, `FK` = clave foránea, `UK` = valor único.
- Se omiten las columnas de auditoría repetidas (`creado_por`, `creado_en`, `actualizado_por`,
  `actualizado_en`) para no saturar. Todas las tablas operativas las tienen.
- Las restricciones compuestas (por ejemplo, único por `tenant` + `material`) están en las
  migraciones y en `data-model.md` de cada spec.
- Los nombres de entidad están en mayúsculas y sin acentos para que Mermaid los acepte.

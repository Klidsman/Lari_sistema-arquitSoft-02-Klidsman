# Escalabilidad de la base de datos, explicada para principiantes

## Por qué importa

PostgreSQL guarda todo lo importante: tenants, materiales, series, stock, asignaciones y
auditoría. Si una consulta tarda, toda la aplicación tarda. La buena noticia: con índices y
consultas bien escritas, 30 usuarios no son un problema.

## Lo que ya está bien hecho

1. **PostgreSQL 16**, sin SQLite ni en pruebas.
2. **Índices en las columnas que se buscan**: por ejemplo, `auditoria_entidad`,
   `auditoria_usuario_fecha` y `auditoria_tenant_fecha`.
3. **Restricciones en la base**, no solo en el código: unicidad, estados válidos y coherencia.
4. **Transacciones** en cada operación de stock: o se aplica todo, o nada.
5. **RLS (Row Level Security)** como barrera extra de aislamiento por tenant.
6. **Paginación** en los listados.

## Cómo leer el rendimiento de una consulta

La herramienta principal es `EXPLAIN ANALYZE`. Ejecuta la consulta y muestra el plan y el tiempo:

```bash
docker compose exec db psql -U lari_app -d lari
```

```sql
EXPLAIN ANALYZE
SELECT * FROM asignaciones_solicitudasignacion
WHERE tenant_id = 1 AND estado = 'ENVIADA'
ORDER BY fecha DESC;
```

Qué mirar:

- **`Seq Scan`** en una tabla grande: falta un índice.
- **`Nested Loop`** con muchas filas: probable N+1.
- **`actual time`** alto: esa consulta es la culpable.

## Índices: cuándo y cómo

Un índice acelera las búsquedas pero hace más lentas las escrituras. Se añade cuando:

- la columna aparece en `WHERE`, `ORDER BY` o `JOIN` con frecuencia;
- la tabla tiene muchas filas;
- `EXPLAIN` muestra `Seq Scan`.

Ejemplo de índice compuesto (tenant + estado + fecha):

```python
class Meta:
    indexes = [
        models.Index(fields=["tenant", "estado", "fecha"], name="asig_tenant_estado_fecha"),
    ]
```

Cada índice nuevo necesita su migración y su prueba.

## Evitar el N+1

El error más común: recorrer una lista y consultar por cada elemento.

```python
# Mal: una consulta por solicitud
for solicitud in Solicitud.objects.all():
    print(solicitud.tenant.nombre)

# Bien: una sola consulta con JOIN
for solicitud in Solicitud.objects.select_related("tenant"):
    print(solicitud.tenant.nombre)
```

Para relaciones inversas se usa `prefetch_related`. Las pruebas con
`django_assert_num_queries` detectan el problema.

## Conexiones

Cada proceso de Gunicorn abre conexiones. `DATABASE_CONN_MAX_AGE=600` las reutiliza 10 minutos.
Si algún día hay muchos procesos, se añade **PgBouncer** delante de PostgreSQL. Para 30 usuarios
no hace falta.

## Cuando la tabla de auditoría crezca

La auditoría crece con cada cambio. Opciones, en orden:

1. **Índices** por fecha y tenant (ya existen).
2. **Archivado** de años anteriores a una tabla histórica.
3. **Particionado** por mes (`PARTITION BY RANGE (fecha)`) si llega a millones de filas.

No se debe borrar auditoría: es un libro inmutable (ADR-009).

## Copias de seguridad

Una base sin respaldo no está escalada: está en riesgo. El procedimiento está en
`docs/restauracion.md`. Regla: **un respaldo que no se ha restaurado no se sabe si sirve**.

## Mantenimiento periódico

PostgreSQL necesita limpieza automática. Comprobar:

```sql
SELECT relname, last_vacuum, last_autovacuum FROM pg_stat_user_tables;
```

Si una tabla no se limpia nunca, revisar `autovacuum`. En un sistema pequeño suele bastar con la
configuración por defecto.

## Métricas que conviene vigilar

- Tiempo de las consultas más lentas (`pg_stat_statements`, si se activa).
- Crecimiento de la base y de la tabla de auditoría.
- Conexiones activas frente al máximo.
- Tamaño de los respaldos.

## Qué NO hacer todavía

- Réplica de lectura: solo si las consultas pesan y se miden.
- Sharding: no aplica a este tamaño.
- Desnormalizar por moda: primero medir.
- Borrar datos para «liberar espacio»: la auditoría no se borra.

## Verificación

- Las consultas de listado usan índices (`EXPLAIN` sin `Seq Scan` en tablas grandes).
- Las pruebas de rendimiento no muestran N+1.
- El respaldo se genera y se restaura en un entorno de prueba.
- La base no crece sin control (auditoría revisada cada cierto tiempo).

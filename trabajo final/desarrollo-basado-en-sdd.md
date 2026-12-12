# Desarrollo basado en especificaciones (SDD), explicado para principiantes

## Qué es SDD

SDD significa **Spec-Driven Development**: primero se escribe *qué* debe hacer el sistema y
*por qué*, después *cómo* se implementa, y solo al final se escribe el código. La especificación
es la fuente de verdad; si el código y la especificación no coinciden, el que está mal es el
código.

En este repositorio el orden de autoridad es:

1. `.specify/memory/constitution.md` — los principios que nunca se rompen.
2. `docs/01-analisis_de_sistema/07-decisiones_arquitectonicas.md` — las ADR.
3. `05-especificaciones/NNN-nombre/spec.md` — qué hace la funcionalidad.
4. `05-especificaciones/NNN-nombre/plan.md` — cómo se implementa.

Si un documento contradice la constitución, **se corrige el documento antes de escribir código**
(principio VIII, «documento primero»).

## Las tres piezas de cada funcionalidad

Cada carpeta en `05-especificaciones/` contiene:

| Archivo | Pregunta que responde | Para quién |
|---|---|---|
| `spec.md` | ¿Qué debe hacer y qué criterios de aceptación tiene? | Negocio y equipo |
| `plan.md` | ¿Con qué apps, modelos y rutas se implementa? | Desarrollo |
| `tasks.md` | ¿En qué orden se hace, tarea por tarea? | Ejecución |

La `spec.md` usa historias de usuario (`US1`, `US2`…) y criterios de aceptación (`CA-01`,
`CA-02`…). Cada criterio debe tener al menos una prueba automatizada.

Las funcionalidades `001`, `002` y `003` tienen diseño completo: además de `spec.md` y
`plan.md`, incluyen `research.md`, `data-model.md`, `contracts/` y `quickstart.md`.

## El flujo de trabajo, paso a paso

El repositorio usa **Spec Kit** con comandos en `.opencode/commands/`:

```
/speckit.constitution   → crea o cambia los principios
/speckit.specify        → escribe la spec de una funcionalidad nueva
/speckit.plan           → escribe el plan técnico
/speckit.tasks          → descompone el plan en tareas
/speckit.implement      → ejecuta las tareas
/speckit.analyze        → comprueba coherencia entre spec, plan y tareas
/speckit.clarify        → resuelve preguntas pendientes
/speckit.checklist      → genera listas de verificación
```

Un ciclo típico:

1. **Escribir la spec.** Qué problema resuelve, quién lo usa, qué criterios de aceptación tiene.
   No se habla de código todavía.
2. **Aclarar dudas.** Si falta una decisión de negocio, se pregunta antes de seguir.
3. **Escribir el plan.** Apps, modelos, rutas, contratos HTTP, migraciones.
4. **Descomponer en tareas.** Formato `- [ ] TNNN [P?] [USn?] descripción con ruta`.
5. **Implementar en orden.** Las tareas fundacionales primero, después por historia de usuario.
6. **Verificar.** Cada criterio de aceptación con su prueba en verde.

## El detalle que confunde a todos: la feature activa

`.specify/feature.json` fija la funcionalidad activa. Los scripts la usan **aunque pidas otra**
en el prompt. Si vas a trabajar en otra, define el override antes:

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = "05-especificaciones/002-materiales"
.\.specify\scripts\powershell\setup-plan.ps1 -Json
```

Sin eso, `setup-plan.ps1` y `setup-tasks.ps1` resolverán `001`. El override se guarda en
`.specify/feature.json`; si solo quieres calcular rutas sin escribirlo, usa
`SPECIFY_FEATURE_NO_PERSIST=1`.

## Cómo escribir una spec que no dé problemas

1. **Una historia de usuario por necesidad real.** «Como responsable de almacén quiero…».
2. **Criterios de aceptación numerados y medibles.** «CA-03: si la cantidad supera el stock
   disponible, se rechaza con el mensaje X».
3. **Mensajes exactos en español.** Si la spec dice un texto, la prueba lo compara literalmente.
4. **Nada fuera de alcance.** Si necesitas algo nuevo, se añade a la spec, no al código por
   sorpresa.
5. **Datos sensibles:** contraseñas y tokens nunca se auditan ni se guardan en claro.

## Cómo saber que vas bien

- `tasks.md` no tiene casillas `[ ]` sin marcar antes de cerrar la funcionalidad.
- Cada `CA-xx` aparece al menos en una prueba.
- `/speckit.analyze` no encuentra contradicciones entre spec, plan y tareas.
- La CI está en verde.

## Errores comunes

| Error | Consecuencia | Solución |
|---|---|---|
| Implementar sin spec aprobada | El código hace cosas que nadie pidió | Escribir o ajustar la spec primero |
| Cambiar un criterio y no su prueba | La suite miente | Actualizar prueba y documento juntos |
| Trabajar en la feature equivocada | Los scripts escriben en `001` | Usar `SPECIFY_FEATURE_DIRECTORY` |
| Mezclar decisión de negocio y de código | Nadie sabe por qué se hizo | Separar spec (qué) y plan (cómo) |

## Dónde mirar

- Constitución: `.specify/memory/constitution.md`
- Especificaciones: `05-especificaciones/`
- Orden global de implementación: `06-plan-implementacion/desglose-tareas.md`
- Reglas del repositorio: `AGENTS.md`

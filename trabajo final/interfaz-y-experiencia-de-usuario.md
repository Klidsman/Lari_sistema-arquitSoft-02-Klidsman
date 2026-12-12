# Interfaz y experiencia de usuario (UI/UX), explicada para principiantes

## Qué significa UI y UX

- **UI (interfaz):** lo que se ve y se toca: botones, tablas, colores, tipografía.
- **UX (experiencia):** cómo se siente usarlo: si encuentra lo que busca, si entiende el error,
  si tiene que esperar sin saber qué pasa.

En Lari, el sistema lo usan tres perfiles: **Administrador de plataforma**, **cuenta del tenant**
y **Responsable de almacén**. Cada uno ve solo lo suyo y con las acciones de su rol.

## Cómo está construida la interfaz

No hay una SPA (React, Vue…). La interfaz es **HTML renderizado por Django + HTMX**:

- Django entrega la página completa la primera vez.
- HTMX pide **fragmentos** de HTML y los inserta sin recargar (por ejemplo, el selector de
  series o la validación de stock).
- El JavaScript propio vive en `static/js/` y es mínimo.
- Los estilos están en `static/css/`, con variables de color y tipografía en `DESIGN.md`.

Ventaja: menos piezas, más rápido de mantener y sin API REST que sincronizar.

## Las piezas de la interfaz

| Carpeta / archivo | Qué contiene |
|---|---|
| `templates/` | Una carpeta por app y `parciales/` para fragmentos reutilizables |
| `templates/base.html` | Estructura común: cabecera, menú, mensajes |
| `static/css/` | Estilos y tokens de diseño |
| `static/js/` | Comportamiento que no puede hacer HTMX |
| `DESIGN.md` | Sistema de diseño: colores, tipografía y reglas |

## Reglas de diseño que ya existen

En `DESIGN.md`:

- **Colores con contraste suficiente**: por ejemplo, grafito `#1f2933` sobre hoja da 13,7:1.
- **Una sola marca gráfica** y una paleta limitada.
- **Tipografía** definida por tokens, no tamaños sueltos.
- **No usar emojis** como iconos: hay iconos propios.

## Principios de UX para este sistema

1. **El error dice qué pasó y qué hacer.** «La cantidad supera el stock disponible», no
   «Error 400».
2. **Todo en español**, incluidos los nombres de campos y los mensajes.
3. **Nunca perder lo escrito.** Si falla una validación, el formulario conserva los datos.
4. **Feedback inmediato.** Mientras HTMX espera, el botón se desactiva y muestra un indicador
   (`hx-indicator`, `hx-disabled-elt`).
5. **Estados vacíos útiles.** «No hay solicitudes pendientes» con una pista de qué hacer.
6. **Acciones destructivas con confirmación** y con el rol correcto.
7. **Fechas y números legibles** en la zona horaria configurada (`America/Lima`).
8. **Tablas con paginación**, no listas infinitas.

## Accesibilidad: lo mínimo que no se negocia

- **Contraste**: texto legible sobre su fondo.
- **Foco visible**: se puede navegar con `Tab`.
- **Etiquetas reales** en los formularios (`<label for="...">`), no solo *placeholder*.
- **Botones con texto o `aria-label`**, no solo un icono.
- **Mensajes de error asociados** al campo.
- **No depender solo del color** para indicar un estado.

Comprobación rápida: recorre el formulario solo con el teclado. Si no puedes, hay un problema.

## Cómo probar la interfaz sin ser experto

1. Abre la página y pregunta: ¿qué es lo primero que veo? ¿Es lo importante?
2. Intenta completar la tarea principal sin leer instrucciones.
3. Provoca un error a propósito. ¿Se entiende el mensaje?
4. Usa la aplicación en una pantalla pequeña (móvil o ventana estrecha).
5. Recorre con `Tab`.
6. Prueba con un lector de pantalla si puedes (NVDA en Windows es gratuito).

## Verificación

- Puedes completar el flujo principal solo con teclado.
- Los mensajes de error están en español y dicen la causa.
- La tabla y los formularios se ven bien en 360 px de ancho.
- Los botones muestran un indicador mientras la petición HTMX está en curso.

## Pendiente

- Una revisión de accesibilidad con lector de pantalla.
- Un inventario de estados vacíos por pantalla.
- Pruebas E2E de los flujos críticos (ver `./pruebas-end-to-end.md`).

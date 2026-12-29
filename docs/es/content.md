# Flujo editorial y modelos de datos

## Define un tipo de contenido

Usa `/settings/content-types`. Asigna un identificador estable y etiquetas legibles. Define el título, los campos obligatorios, la validación y los metadatos opcionales. Usa un objeto para agrupar campos relacionados, una lista para entradas repetidas y bloques para secciones que ordena el editor. Prueba un registro con los campos opcionales vacíos y otro con varios elementos anidados.

Antes de renombrar un campo, hacerlo obligatorio o eliminar un tipo, exporta el esquema y revisa las dependencias. En integraciones, usa `GET /api/content-types/{name}/dependencies` y luego una vista previa con `dry_run=true` en las importaciones o actualizaciones compatibles. Para proteger el cambio, proporciona el valor original de `expected_updated_at`. Un esquema nuevo también puede exigir migrar datos, adaptar plantillas y regenerar tipos.

## Edita una página publicada

1. Busca el registro por tipo, título o dirección. Abre una revisión de trabajo para mantener disponible la versión pública actual. Espera a ver el número de revisión guardada antes de cerrar la pestaña.
2. Comenta los cambios en el campo o bloque correspondiente. Marca la conversación como resuelta tras corregir el valor. Los debates internos son independientes de los comentarios públicos de los lectores. Comprueba todas las [traducciones](translations.md) modificadas en esta revisión.
3. Asigna un revisor con permiso para publicar o deja la revisión sin asignar para otro editor autorizado. Envíala a revisión. Los campos pasan a ser de solo lectura. El revisor puede aprobarla o devolverla con comentarios.
4. Publica la versión aprobada o elige una hora según la zona horaria del navegador. El planificador la procesa en el siguiente ciclo. Si cambia tras la aprobación, necesita otra revisión. Si ya pasó la hora de retirada, revisa el registro y vuelve a programarla.

## Calendario, conflictos e historial

En `/calendar`, busca el elemento en la cola, muévelo a una fecha, confirma la hora y vuelve a abrir la ficha. Distingue entre publicación, revisión programada y retirada. Un borrador en curso y una versión aprobada ofrecen acciones distintas.

Si otro editor guarda antes, compara los valores de base, locales y del servidor. Elige un valor por campo. Las listas y los bloques se eligen como unidades completas. Confirma el resultado combinado antes de reanudar el guardado automático. Si el navegador ofrece una copia de recuperación, comprueba la revisión y la cuenta antes de aplicarla. Restaura versiones anteriores como borradores nuevos y revisa la vista previa antes de publicar.

## Revisión independiente y vista previa

Activa la revisión por otra persona en los ajustes del sitio. Está desactivada por defecto. Guarda el borrador y abre la copia de trabajo. Quien haya editado esta versión o sus traducciones no puede aprobarla. El revisor necesita acceso al contenido y `content:publish`, además de `translations:publish` si hay traducciones. Tras cualquier cambio solicita otra revisión. La publicación directa no permite eludir esta regla.

Un administrador con `settings:manage` consulta `GET /api/editorial/policy` y envía `PUT /api/editorial/policy` con la `version` actual. En caso de conflicto, vuelve a consultar el ajuste. Este ejemplo activa la revisión en todo el sitio.

```json
{ "enabled": true, "version": 1 }
```

En el campo de relación busca servicios o artículos por su título en el idioma elegido. Antes de eliminar comprueba las páginas, copias de trabajo, traducciones y formularios visibles para ti. Los comentarios siguen al bloque por su identificador permanente. Si se elimina el bloque o no puede confirmarse un vínculo antiguo, la nota se conserva en el historial.

Compara la página publicada y el borrador también en la vista móvil. Para contenido nuevo verás la futura página. El tema declara `previewRoutes` en `theme.json`. Usa `/[locale]/catalog/[slug]` para indicar el idioma en la ruta o `/services/[slug]?lang=[locale]` como parámetro. Los tipos propios requieren una página en el tema. Envía `preview_token` a la API como `draft_token` con `require_preview=true` y desactiva la caché. Tras actualizar genera enlaces de vista previa nuevos.

Para comparar, permite que el panel incorpore páginas del tema. Las publicaciones directas ya programadas se suspenden mientras la revisión independiente esté activa. Consulta el calendario antes de desactivarla.

## Cola editorial

En `/content/work` elige un estado o muestra solo las tareas que tienes asignadas. Ambos filtros se aplican a todas las tareas que puedes abrir. Usa los botones de abajo para avanzar o retroceder de 30 en 30. Actualiza la lista para volver a las más recientes.

Sin parámetros, `GET /api/editorial` sigue devolviendo hasta 150 registros. Para paginar, envía `paged=true` y `limit=30`. Puedes añadir `state=review` y `assigned_to_me=true`. Lee `items` y pasa `next_cursor` como `cursor` con los mismos filtros hasta que su valor sea `null`. Usa `offset` por separado.

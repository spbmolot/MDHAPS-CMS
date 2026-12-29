# Editor visual y secciones reutilizables

## Activa el editor

En el esquema de página, comprueba que `page.blocks` sea de tipo `blocks` y que el tema activo admita los tipos de bloque necesarios. Consulta `examples/page-builder/content-types.json`. Guarda una copia del esquema actual y previsualiza la importación antes de aplicarla. El editor exige permiso de escritura en el registro o la traducción.

Abre el editor visual junto a una página o desde su formulario de edición. También puedes abrir una revisión de trabajo añadiendo `&visual=1` a su URL actual. Los bloqueos de revisión siguen vigentes.

En un sitio existente, actualiza primero el tema. Si ya existe `blocks`, abre los ajustes del tipo `page` y pulsa **Añadir secciones que faltan**. Los campos y las secciones existentes se conservan. Revisa la lista y guarda el esquema. Para Studio, consulta el ejemplo `examples/studio/site.json`.

## Crea una página

1. Elige un diseño o una sección de la biblioteca. Si ya hay contenido, los elementos nuevos se añaden tras el bloque seleccionado. Default admite portada, tarjetas, texto, galería y llamada a la acción. Studio incluye portada y catálogo de servicios. Ambos temas también incluyen cifras destacadas (`stats`), pasos (`steps`), citas (`quote`), tarifas (`pricing`) y preguntas frecuentes (`faq`).
2. Edita el texto directamente. Usa el panel lateral para enlaces, imágenes y listas anidadas. Arrastra el control o usa las flechas. Usa Estructura para encontrar secciones en páginas largas.
3. Ajusta el relleno y el radio de las esquinas. Elige los colores del texto y del fondo, una imagen de fondo, la fuente, el tamaño, el grosor y la alineación. En las cuadrículas puedes elegir de 1 a 4 columnas y ajustar la separación entre elementos.
4. Para reutilizar el diseño, cópialo, selecciona otra sección y pega los estilos. El contenido de la segunda sección se conserva. Se copian los ajustes de todos los tamaños de pantalla.

## Contenedores y columnas

Añada un contenedor (`container`) y ábralo en la estructura. Arrastre una sección a su interior o utilice los botones para moverla. La lista `blocks` debe contener de 1 a 12 elementos. Puede anidar un nivel más de contenedores. La portada `hero` y el catálogo de servicios `service_grid` se mantienen en el nivel superior.

Elija de 1 a 4 columnas. En `tracks` asigne a cada columna un peso de 1 a 12. Por ejemplo, con `[2, 1]` la primera columna mide el doble que la segunda. Defina el espacio y la alineación vertical (`vertical`). Indique en cada sección anidada cuántas columnas ocupa (`span`, de 1 a 4). Cambie las proporciones en tabletas o use `[1]` en móviles. La sección ocupará como máximo las columnas disponibles. Si la cuadrícula mide menos de 240 píxeles de ancho, pasa a una sola columna para que quepa el contenido.

## Adapta una sección a distintas pantallas

Introduce un ancho de entre 320 y 2560 píxeles en la barra de herramientas superior. El editor cambia automáticamente al modo correspondiente.

1. Ordenador, 1280 píxeles. Define los estilos de base para todas las pantallas. Por ejemplo, muestra las tarifas en tres columnas.
2. Tableta, 768 píxeles. Por debajo de 1024 píxeles, los ajustes de la tableta sustituyen solo los valores de base que cambies. Elige dos columnas.
3. Teléfono, 390 píxeles. Por debajo de 640 píxeles, los ajustes del teléfono se aplican sobre los de la tableta. Elige una columna. Restablece ese valor en el teléfono para recuperar las dos columnas de la tableta. Si lo restableces también en la tableta, volverás a las tres columnas iniciales.

La visibilidad sigue las mismas reglas. Para mostrar en el teléfono una sección oculta en la tableta, cambia a la vista del teléfono. Selecciona la sección en **Estructura** y desmarca **Ocultar sección** en **Diseño**. Los bloques ocultos permanecen en el código de la página. Nunca incluyas datos privados en ellos.

Si ocultas la portada principal y no queda visible ningún otro encabezado de primer nivel, el tema muestra el título de la página como `h1`.

Si quitas la imagen de fondo en la vista del teléfono, seguirá apareciendo en pantallas más grandes. Restablece el ajuste de la imagen para recuperar el fondo heredado. También puedes restablecer todos los ajustes de un tamaño o recuperar los estilos del tema en todas las pantallas.

Cambia de idioma y comprueba el contraste y los saltos de línea en los tres anchos. Pulsa **Aplicar** para pasar los cambios al formulario de la página. Guarda el borrador y abre la vista previa del sitio antes de publicar.

## Conjuntos de páginas y estilos globales

La biblioteca incluye tres conjuntos. Sora está pensado para un taller de cerámica, Loopline para un estudio de productos digitales y Bruma para cabañas en el bosque. Revise las direcciones propuestas y modifíquelas si hace falta. El sistema comprueba los permisos y las direcciones antes de crear tres borradores en una sola operación. En caso de conflicto, no crea borradores ni sustituye las páginas existentes. También puede insertar una página como copia después de la sección elegida. Revise los enlaces, los textos y los precios de ejemplo en euros antes de publicar.

En el diseño de la portada, elige una ilustración para cada tamaño de pantalla o vuelve a la del tema. En Default tiene prioridad la imagen de portada que hayas subido.

Con el permiso `settings:manage` puede probar los estilos de un conjunto y ajustar la paleta, las fuentes, el ancho, los espacios y las esquinas redondeadas. La vista previa no cambia el sitio. Los estilos globales se guardan por separado y afectan de inmediato a todas las páginas del tema activo, incluso mientras edita un borrador. Los ajustes de cada sección en `_design` prevalecen sobre los globales. La paleta oscura y el color de acento personal del visitante conservan su prioridad.

## Reutilizar y deshacer

Usa deshacer y rehacer al editar. Guarda una sección frecuente en la biblioteca e inserta una copia en otra página. Revisa enlaces, traducciones y textos alternativos de las imágenes de la copia. Para cambios ya guardados usa el [historial de revisiones](content.md). Comprueba la compatibilidad del tema antes de cambiar de plantilla.

En Studio, el editor y el sitio consultan los servicios publicados mediante `POST /api/public/studio/services`, con hasta 100 identificadores por solicitud. El catálogo proporciona el plazo en el idioma elegido. Si falta un servicio, compruebe su dirección y estado de publicación.

## Mantener el vínculo entre secciones

Al mover una sección, se conserva su identificador. Una copia y todos los bloques anidados copiados reciben identificadores nuevos. Puedes cambiar el orden en la traducción. Studio hereda el diseño de las secciones vinculadas del original. Default admite estilos propios. Para una sección independiente, elige la opción de usarla solo en el idioma actual.

Si no se pueden vincular automáticamente dos citas, compáralas con el original en el editor de traducciones y elige la sección correspondiente a cada una. Si el original aún no tiene identificadores, guárdalo con permisos de edición o pide al administrador que prepare las páginas antiguas. Comprueba la vista móvil y la función de deshacer antes de publicar.

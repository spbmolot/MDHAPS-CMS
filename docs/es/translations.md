# Centro de traducción

## Configura los idiomas

Activa los idiomas y elige el predeterminado en `/settings/locales`. La interfaz admite inglés, ruso, árabe, alemán, español, francés, hindi, japonés, portugués y chino. El idioma de la interfaz y el del contenido son independientes. Puede que no haya contenido publicado en el idioma solicitado. Revisa la navegación, los formularios y los metadatos de cada idioma público.

## Un cambio de 12 a 16 semanas

1. Publica un servicio con un plazo de 12 semanas y prepara dos traducciones. Guarda el original de nuevo con 16 semanas. Abre `/translations`, filtra por tipo o título y selecciona las traducciones desactualizadas.
2. Abre una celda. Compara el original anterior, el nuevo y el valor traducido. Corrige el texto y los valores repetidos en bloques. Confirma la traducción frente al original actual y envíala o publícala según tus permisos.
3. Vuelve al mismo filtro. El segundo idioma debe seguir pendiente. Repite el proceso para ese idioma y comprueba la página pública y el [informe SEO](seo.md).

Al cambiar `minimum_weeks` de 12 a 16, Studio actualiza la etiqueta automáticamente. Revise las descripciones que aún mencionan el plazo anterior. El ejemplo anterior supone que ambas traducciones lo incluyen. Cambiar un campo compartido por sí solo no obliga a revisar todos los idiomas.

Al abrir una traducción nueva, el editor carga el esquema y el contenido en paralelo. Si falla alguna solicitud, vuelve a intentarlo. El editor espera ambas respuestas para evitar que aparezca un campo vacío.

## Cómo leer la matriz

| Estado      | Qué hacer                                                                         |
| ----------- | --------------------------------------------------------------------------------- |
| `missing`   | Crea una traducción al idioma de destino.                                         |
| `unknown`   | El historial del original está incompleto. Compara el texto completo manualmente. |
| `stale`     | Revisa las diferencias guardadas y actualiza la traducción.                       |
| `draft`     | Termina de editar antes de solicitar una revisión.                                |
| `review`    | Pide una decisión al revisor responsable.                                         |
| `published` | Confirma la URL pública y el original actual.                                     |

La matriz cuenta celdas de idioma. Cada página de resultados contiene originales distintos. Si hay ediciones simultáneas, vuelve a abrir la traducción más reciente y concilia las diferencias antes de guardar. El servidor usa el identificador y la versión de la revisión para distinguir una traducción sustituida de una edición. La primera solicitud tras reiniciar crea un índice de estados en memoria.

Para comparar traducciones en PostgreSQL, aplique todas las migraciones pendientes hasta la `032` inclusive. La matriz omite los estilos de los bloques en `_design` y los campos de primer nivel con `shared: true`. El historial conserva todos los cambios. Si queda una cifra anterior en la traducción, corríjala o confirme la diferencia. En la API envíe `confirm_numbers` junto con el valor actual de `expected_source_version`.

El porcentaje mide los campos de texto traducibles completados, incluidos los anidados. Excluye los campos compartidos y multimedia. Las cadenas vacías y las copias literales del original en borradores no cuentan. Al publicar se puede aprobar un texto idéntico. Puede omitir campos, pero los valores enviados deben respetar su tipo. Revise los datos antiguos si el editor indica una discrepancia.

Desde `core/api` ejecute `python -m scripts.translation_quality` para revisar sin escribir. Tras hacer una copia de seguridad, use `python -m scripts.translation_quality --apply` para recalcular los porcentajes guardados sin cambiar el texto.

La comprobación busca cifras junto a la palabra que indica semanas. Revise manualmente los plazos escritos con letras. Si la cifra anterior se refiere a otro servicio, confirme la diferencia tras revisarla.

## Comprobar las páginas existentes

Ejecuta el primer comando desde `core/api`. No modifica datos. Revisa el informe y verifica la copia de seguridad. Pausa la edición durante el segundo comando. Añadirá identificadores a los registros actuales y a las coincidencias inequívocas de las traducciones. Se conservan los textos y el historial.

```sh
python -m scripts.block_identity
python -m scripts.block_identity --apply
```

Revisa `unresolved` en el editor. Corrige los registros marcados como `invalid`. Si hay `conflicts`, repite la comprobación. Los primeros 50 casos aparecen en `examples`. Al repetir el proceso se conservan los identificadores asignados.

Si no se pueden vincular automáticamente dos citas, compáralas con el original en el editor de traducciones y elige la sección correspondiente a cada una. Si el original aún no tiene identificadores, guárdalo con permisos de edición o pide al administrador que prepare las páginas antiguas. Comprueba la vista móvil y la función de deshacer antes de publicar.

## Revisión de cifras

Si el plazo cambia de 12 a 16 semanas, revisa cada campo señalado en cada idioma afectado. El sistema también reconoce ١٢, １２ y १२. Corrige la traducción o confirma por separado cada diferencia intencionada. Repite la revisión tras editar.

En `submit`, la respuesta `422` con código `review_numbers` enumera todos los campos afectados en `detail.checks`. Vuelve a enviar la misma revisión con los valores comprobados de `numbers[].id` en `number_confirmations`. El indicador general `confirm_numbers` solo sirve para actualizar directamente una traducción individual. Si recibes `number_review_expired`, cancela la publicación programada si la hay, vuelve a abrir la revisión y envíala a aprobación.

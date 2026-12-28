# Importaciones y entorno de pruebas

## Preparar la exportación

Haz una copia de seguridad del sitio y ejecuta `init_db.py` para la migración `028`. Abre `/transfer` con el permiso `content:write`. Cada carga en UTF-8 admite en total hasta 8 MiB, 1000 registros de origen incluidos los omitidos y 120 000 caracteres por campo. Divide las exportaciones grandes por fecha o página de la API. La API anterior sin `migration: true` admite 2 MiB y 200 registros.

Exporta solo contenido que puedas compartir. Elimina los secretos y datos personales antes de subirlo. El asistente identifica el formato por su estructura y omite los registros que reconoce como privados, protegidos por contraseña o propios del sistema. Evita mezclar formatos y usar DTD o declaraciones de entidades XML. Los ejemplos nuevos están en `examples/migration/`.

| Origen | Qué guardar | Ejemplo |
| --- | --- | --- |
| [WordPress WXR](https://wordpress.org/documentation/article/tools-export-screen/) | En «Herramientas → Exportar», selecciona entradas o páginas en XML. | `examples/studio/wordpress-demo.xml` |
| WordPress REST [posts](https://developer.wordpress.org/rest-api/reference/posts/) / [pages](https://developer.wordpress.org/rest-api/reference/pages/) | Guarda la respuesta JSON con `type`, `link`, `title.rendered` y `content.rendered`. | `wordpress-rest.json` |
| [Ghost](https://ghost.org/help/exports/) · [JSON](https://docs.ghost.org/migration/custom) | Usa `data.posts` o `db[0].data.posts`. El HTML tiene prioridad. Comprueba si faltan tarjetas al simplificar Lexical, Mobiledoc y texto. | `ghost.json` |
| [Drupal JSON:API](https://www.drupal.org/docs/core-modules-and-themes/core-modules/jsonapi-module/fetching-resources-get) | Guarda `data` para `node--article` o `node--page` con `attributes.body` y `path.alias`. Da preferencia al texto procesado. | `drupal.json` |
| [Joomla Web Services](https://manual.joomla.org/docs/next/web-services-api/) | Usa `data` de `/api/index.php/v1/content/articles` con `attributes.text` o con `introtext` y `fulltext`. Incluye solo artículos públicos. | `joomla.json` |
| [JSON Feed](https://www.jsonfeed.org/version/1.1/) / [RSS 2.0](https://www.rssboard.org/rss-specification) / [Atom](https://www.rfc-editor.org/rfc/rfc4287.html) | Usa `items` con `content_html` o `content_text`, `item` con `content:encoded` en RSS o `entry` con `content` en Atom. Revisa los títulos deducidos y los resúmenes usados cuando falta el texto completo. | `jsonfeed.json` / `rss.xml` / `atom.xml` |
| CSV / JSON | Proporciona `title` y `body` o `content`. Usa un CSV con cabecera, una matriz JSON o un objeto con `items`. Incluye la antigua `url` si está disponible. | ↓ |

```csv
type,slug,title,body,excerpt
post,summer,Summer,"<p>Our garden is open.</p>",News
page,services,Services,What we do,
```

```json
[{ "type": "page", "slug": "team", "fields": { "title": "Team", "body": "About us" } }]
```

## Exportación opcional de WordPress desde la línea de comandos

Desde `core/api`, sustituye la dirección de ejemplo por la dirección pública raíz del sitio. Solo se admiten entradas y páginas públicas sin contraseña mediante HTTPS por el puerto 443. No se admiten inicios de sesión, proxies ni redirecciones.

```sh
python -m scripts.export_wordpress https://example.org/blog --output ./wp-export --media
```

Tras una interrupción, repite el comando con `--resume`. Usa otra carpeta si cambian los filtros o los datos. Selecciona `--types posts pages`, un intervalo UTC como `--after 2024-01-01 --before 2025-01-01` o un límite como `--limit 500`. Consulta `--help`. Para el contenido, selecciona uno o varios archivos `part-*.json` de la misma ejecución. El asistente los combina por orden numérico. La selección completa no puede superar los 8 MiB ni los 1000 registros.

Con `--media`, la herramienta puede guardar imágenes JPEG, PNG, WebP y GIF de `wp-content/uploads` del mismo sitio para `img src` y `featured_media`. Cada archivo admite hasta 8 MiB y 25 MP. Ajusta `--media-limit` entre 1 y 1000 URL. Conserva `media-map.json` y `media/` juntos.

## Revisar e importar

1. Revisa el HTML depurado, las advertencias y los campos obligatorios. El título y el cuerpo no pueden estar vacíos. Se eliminan los scripts, el marcado no admitido y los enlaces inseguros.
2. Comprueba la transliteración del cirílico y las direcciones reservadas. Si hay conflictos, elige un nombre disponible. El asistente no sobrescribe contenido existente.
3. Los elementos ya importados se omiten incluso si cambian de nombre. En las exportaciones de WordPress por WXR y CLI se usa la dirección del sitio junto con el ID del registro si se dispone de ambos. En los demás casos se usa la antigua URL absoluta o, si falta, una huella del contenido. Compara manualmente las versiones marcadas como `changed`.
4. Para copiar las imágenes asociadas, selecciona por separado toda la carpeta de exportación y confirma la carga con `media:write:own`. El servidor no descarga URL remotas. Al cancelar la importación, los archivos subidos permanecen en la biblioteca compartida.
5. Importa los borradores seleccionados en lotes de 50. Si cambia el destino, repite la vista previa. Con Default, los enlaces por URL al contenido seleccionado y al importado anteriormente se adaptan a `/blog/slug` para entradas y `/slug` para páginas. Revisa los demás enlaces a mano.
6. Descarga el informe de URL en CSV o JSON. Revisa los borradores y publícalos por separado antes de configurar las redirecciones. Comprueba los temas personalizados y Studio aparte. Studio exige `blocks` en las páginas y no incluye blog.

Planifica el traslado de archivos, usuarios, temas, comentarios, traducciones y ajustes por separado. No se transfieren automáticamente.

## Prepara los cambios seleccionados

En `/sandbox`, limita la selección a 1–1000 registros. Crea una copia, edita campos o bloques, compara las rutas modificadas y previsualiza. Los servicios conectados de Studio pueden seguir mostrando datos en vivo. La copia abarca el contenido seleccionado y no sirve como copia de seguridad completa del servidor.

Aprueba los cambios, revisa las direcciones de destino y aplica solo los elementos seleccionados con `content:publish`. Los registros publicados se actualizan en el sitio y los borradores siguen siendo borradores. Resuelve los conflictos con la versión actual antes de reintentar. Eliminar el entorno de pruebas no deshace los cambios aplicados. Usa el [historial de revisiones](content.md) para revertirlos.

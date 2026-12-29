# Importaciones y entorno de pruebas

**`2.0.0-beta.3` aún no se ha publicado. Usa solo una copia de prueba aislada. Conserva el código anterior, haz una copia de seguridad de los datos y prueba la reversión antes de actualizar.**

[MDHAPS 2.0.0-beta.3](releases.md) comprueba que controlas el sitio de origen antes de importar por dominio. Las imágenes se mantienen privadas durante la revisión. Instala la API y el panel de administración de la misma versión.

Haz una copia de seguridad y aplica las migraciones hasta la `032` inclusive mediante `init_db.py`. Abre `/transfer` con `content:write`. La importación por dominio requiere además `settings:manage` y Redis. También necesitas Redis para guardar temporalmente imágenes de archivos.

## Quién puede trasladar contenidos

Traslada tu propio sitio o actúa por encargo de su titular. Acuerda con el cliente los orígenes, el destino, los contenidos, las imágenes y el plazo de conservación. Verificar el dominio demuestra el control técnico. Revisa por separado los permisos de los autores y las licencias. Respeta los requisitos de inicio de sesión, los CAPTCHA, las restricciones de acceso y las prohibiciones de descarga automática.

Confirma tu autorización solo si puedes declarar lo siguiente.

> Tengo permiso para trasladar los contenidos e imágenes seleccionados y para tratar los datos personales que contienen. He revisado las condiciones de uso del origen y el alcance del encargo.

La migración se ejecuta en tu instalación de MDHAPS. Guarda las exportaciones y los informes fuera de Git y de los directorios públicos. Excluye contraseñas, claves, datos de pago, listas de clientes y datos personales innecesarios. Revisa también los pies de foto y los metadatos. Limita el acceso a quienes realizan la migración. Elimina las copias cuando dejen de ser necesarias.

## Importación por dominio

Escribe `example.org` o la URL completa de la instalación, por ejemplo `https://example.org/blog`. Confirma tu autorización y elige un método de verificación. Copia los valores exactos del asistente. En la tabla, `<base>` representa la URL de instalación, `<host>` el nombre del servidor y `<token>` el código recibido. Dispones de 15 minutos y cinco intentos. Espera a que se actualice el DNS o la caché del sitio antes de volver a intentarlo.

| Método | Pasos en el sitio de origen |
| --- | --- |
| `dns` | Crea un registro TXT en `_mdhaps.<host>` con el valor `mdhaps-site-verification=<token>`. |
| `file` | Coloca en `<base>/.well-known/` un archivo de texto con el nombre y el contenido exactos que indica el asistente. |
| `meta` | Inserta `<meta name="mdhaps-site-verification" content="<token>">` en el `<head>` de la página de inicio de la instalación. |
| `wordpress` | Descarga `mdhaps-ownership.php` desde el asistente, colócalo en `wp-content/plugins/` y activa el complemento. Escribe el código en Ajustes → MDHAPS. Comprueba `<base>/wp-json/mdhaps/v1/ownership`. |
| `api` | Devuelve `{"proof":"<token>"}` en `<base>/.well-known/mdhaps-verification.json`. |

Inicia la verificación. Hasta que se complete, el asistente solo solicita la prueba de control. Pide un código nuevo si el tuyo caduca. No compartas contraseñas, claves de API ni acceso al DNS. Publica únicamente el código que hayas solicitado para esta instalación.

Sirve el archivo como `text/plain` y la respuesta de la API como `application/json`. En MDHAPS Ownership pega solo el código y pulsa `Publish for 15 minutes`. Para revocarlo, pulsa `Revoke` o desactiva el complemento. Inicia el análisis en los 15 minutos siguientes a la recepción del código. El asistente volverá a verificarlo antes de descargar. El canal completo debe ajustarse a 8 MiB y 1000 entradas aunque selecciones menos.

Tras la verificación, revisa el origen detectado. Elige un límite de 1 a 1000 entradas y páginas públicas de WordPress o un único canal público RSS, Atom o JSON Feed. Indica la ruta del canal dentro de la instalación desde la raíz del dominio, por ejemplo `/blog/feed/`, sin parámetros ni fragmentos. Solo WordPress admite la descarga automática de imágenes. Si falla la detección, comprueba la ruta o carga manualmente una exportación autorizada. Espera a que termine el análisis, retira la prueba y desactiva el complemento temporal.

En el asistente de WordPress, `wp_type` permite elegir entradas (`posts`), páginas (`pages`) o ambas (`both`, valor predeterminado). En este último caso se alternan hasta el límite conjunto. Compare en `wp_counts` (`total`, `included`, `skipped`, `remaining`) el total declarado por tipo y las cantidades incluidas, omitidas y pendientes. Para el resto elija un tipo o exporte por fechas desde la consola. Omita la opción para fuentes de noticias.

El asistente usa HTTPS público en el puerto 443, valida las direcciones, bloquea redes internas, inicios de sesión y redirecciones y respeta `robots.txt`. Se permite una solicitud por segundo y por servidor, hasta 240 solicitudes en cinco minutos. Si superas el límite, reduce la selección. Si el sitio prohíbe las descargas, pide una exportación al titular.

## Trasladar un sitio WordPress grande por lotes

En Importación, elija WordPress por lotes. Verifique sus permisos sobre la instalación exacta, incluida la ruta. Seleccione entradas, páginas o ambas. Las imágenes requieren `media:write:own`. Empiece con el inventario. El asistente lee hasta 100 000 elementos públicos en lotes de 1 a 50 sin crear borradores.

Revise la lista y confirme por separado la creación de borradores. Solo entonces se copian las imágenes a la biblioteca. Los archivos pueden tener direcciones públicas antes de publicar el contenido. Los cambios y la posición de lectura se guardan juntos para cada lote. Puede cerrar la pestaña.

Cada verificación permite 240 solicitudes, incluidas las comprobaciones de permisos y de las reglas del sitio. Vuelva a verificar la misma dirección después de 15 minutos o al agotar el cupo. Un código nuevo sustituye la sesión anterior. Tras una desconexión o un reinicio, abra la tarea y continúe desde el último lote guardado. Si la lista de origen cambió, repita la comparación.

Tras una pausa, el asistente selecciona el último método de verificación del registro de la tarea y genera un código nuevo. El propietario del sitio de origen coloca el código y puede revocarlo. El enlace a los ajustes del complemento de WordPress no transmite el código. Pulsa el botón de verificación. Cuando se confirmen los permisos, el asistente reanudará el inventario o la comparación. La creación de borradores sigue requiriendo una confirmación aparte.

Antes del lanzamiento, compare el original, la última importación y el borrador actual. Se conservan los cambios del equipo editorial. Revise los conflictos, las entradas ausentes y los archivos no disponibles. Cancelar conserva los archivos y distingue los borradores intactos de los editados. El propietario debe aprobar por separado la publicación y el cambio de dominio.

Descargue el registro de contenidos, enlaces e imágenes `report.csv`, la tabla de direcciones `redirects.csv` y el resumen de lotes `summary.json`. Compruebe los bucles, las cadenas y los destinos que faltan. La tabla señala posibles errores 404. Para comprobar las respuestas HTTP reales tras la publicación, guarde la tabla con el nombre indicado, sustituya la dirección de ejemplo por la de su sitio y ejecute el siguiente comando desde `core/api`.

```bash
python -m scripts.wp_redirects --origin https://www.example.org --input redirects.csv --output result.csv --offset 0 --limit 100
```

El comando revisa hasta 500 filas por ejecución con una solicitud por segundo como máximo y sin seguir redirecciones. Cambie `--offset` y el nombre del archivo de salida para el siguiente lote. Revertir la migración `030` borra el registro y los puntos de reanudación. Antes, haga una copia de seguridad.

## Copias temporales

Redis guarda un espacio privado por cuenta durante 30 minutos desde la verificación del dominio o la creación del espacio para subir archivos. Un espacio nuevo sustituye al anterior. Al cancelar o vencer el plazo, se borra la copia temporal. Los borradores y archivos ya incorporados se conservan. Restringe el acceso a Redis en tu servidor. Las instantáneas y copias de seguridad pueden retener datos más tiempo. Fija también su plazo de conservación.

El espacio privado admite hasta 100 imágenes con un total de 32 MiB, cada una de hasta 8 MiB y 25 MP. El asistente acepta archivos JPEG, PNG, WebP y GIF sin animación y elimina los metadatos.

El registro de auditoría recoge el método, el host, el identificador de operación, los eventos y los contadores. Excluye los códigos de verificación y los textos de los artículos. Limita el acceso al registro y a los del proxy.

## Preparar la exportación

Para un archivo local, confirma tus derechos antes de la vista previa. La API exige `rights: true` en `/api/transfer/preview` y `/api/transfer/apply` incluso para clientes anteriores. Envía `confirm: true` solo al guardar la selección revisada. Hay ejemplos en `examples/migration/README.md`.

Cada carga en UTF-8 admite en total hasta 8 MiB, 1000 registros de origen incluidos los omitidos y 120 000 caracteres por campo. Divide las exportaciones grandes por fecha o página de la API. La API anterior sin `migration: true` admite 2 MiB y 200 registros.

Los instaladores del servidor limitan el cuerpo de la solicitud a 12 MiB en Nginx e IIS. Al subir archivos locales, las secuencias de escape de las comillas y los saltos de línea en JSON aumentan el tamaño de la solicitud. Si el servidor la rechaza por su tamaño, divide la exportación en partes más pequeñas aunque el archivo no supere los 8 MiB.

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
python -m scripts.export_wordpress https://example.org/blog --output ../../../wp-export --media --confirm-rights --verify file
```

Cada ejecución, incluso con `--resume`, requiere `--confirm-rights` y `--verify`. Elige uno de los cinco métodos anteriores. Coloca el nuevo código donde se indique y pulsa Intro en 15 minutos. Retira el código tras la exportación. Guarda los datos en una carpeta privada fuera de Git y de la raíz del sitio. En las exportaciones largas, la herramienta comprueba el código y `robots.txt` cada cinco minutos. Si la exportación dura más de 15 minutos, elige un método que mantenga el código disponible, como un archivo.

Tras una interrupción, repite el comando con `--resume`. Usa otra carpeta si cambian los filtros o los datos. Selecciona `--types posts pages`, un intervalo UTC como `--after 2024-01-01 --before 2025-01-01` o un límite como `--limit 500`. Consulta `--help`. Para el contenido, selecciona uno o varios archivos `part-*.json` de la misma ejecución. El asistente los combina por orden numérico. La selección completa no puede superar los 8 MiB ni los 1000 registros.

Con `--media`, la herramienta puede guardar imágenes JPEG, PNG, WebP y GIF de `wp-content/uploads` del mismo sitio para `img src` y `featured_media`. Cada archivo admite hasta 8 MiB y 25 MP. Ajusta `--media-limit` entre 1 y 1000 URL. Conserva `media-map.json` y `media/` juntos.

## Revisar e importar

1. Revisa el HTML depurado, las advertencias y los campos obligatorios. El título y el cuerpo no pueden estar vacíos. Se eliminan los scripts, el marcado no admitido y los enlaces inseguros.
2. Comprueba la transliteración del cirílico y las direcciones reservadas. Si hay conflictos, elige un nombre disponible. El asistente no sobrescribe contenido existente.
3. Los elementos ya importados se omiten incluso si cambian de nombre. En las exportaciones de WordPress por WXR y CLI se usa la dirección del sitio junto con el ID del registro si se dispone de ambos. En los demás casos se usa la antigua URL absoluta o, si falta, una huella del contenido. Compara manualmente las versiones marcadas como `changed`.
4. Las imágenes requieren `media:write:own`. Para importar archivos, selecciona por separado toda la carpeta exportada. Revisa las imágenes asociadas antes de confirmar la creación de borradores. Las imágenes añadidas a la biblioteca son de acceso público por URL aunque el texto siga siendo un borrador.
5. Importa los borradores seleccionados en lotes de 50. Si cambia el destino, repite la vista previa. Con Default, los enlaces por URL al contenido seleccionado y al importado anteriormente se adaptan a `/blog/slug` para entradas y `/slug` para páginas. Revisa los demás enlaces a mano.
6. Descarga el informe de URL en CSV o JSON. Revisa los borradores y publícalos por separado antes de configurar las redirecciones. Comprueba los temas personalizados y Studio aparte. Studio exige `blocks` en las páginas y no incluye blog.

Planifica por separado la migración de otros archivos, cuentas, temas, complementos, comentarios, vínculos entre traducciones y ajustes.

## Retirada del permiso y reclamaciones de derechos

Si eres titular de los derechos, contacta en privado con el responsable del sitio de destino. Indica las URL del original y de la copia, el contenido afectado, tu autoridad, la medida que solicitas y un canal de respuesta seguro. Evita publicar documentos personales o contraseñas en foros públicos.

Como responsable, publica un medio de contacto. Detén la migración, borra la copia temporal, pide al administrador de origen que retire el código y revoca el acceso si procede. Restringe el acceso a las páginas, imágenes y copias en caché afectadas mientras revisas el caso. Comprueba el encargo, las licencias y los registros pertinentes. Documenta el resultado, corrige o elimina las copias afectadas y responde en privado. Retirar el código por sí solo no revierte la importación.

## Prepara los cambios seleccionados

En `/sandbox`, limita la selección a 1–1000 registros. Crea una copia, edita campos o bloques, compara las rutas modificadas y previsualiza. Los servicios conectados de Studio pueden seguir mostrando datos en vivo. La copia abarca el contenido seleccionado y no sirve como copia de seguridad completa del servidor.

Aprueba los cambios, revisa las direcciones de destino y aplica solo los elementos seleccionados con `content:publish`. Los registros publicados se actualizan en el sitio y los borradores siguen siendo borradores. Resuelve los conflictos con la versión actual antes de reintentar. Eliminar el entorno de pruebas no deshace los cambios aplicados. Usa el [historial de revisiones](content.md) para revertirlos.

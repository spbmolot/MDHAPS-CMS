# Multimedia y comentarios

## Prepara y organiza los archivos

1. Abre `/media` y sube una imagen que puedas redistribuir. Abre la vista previa para editar el texto alternativo y el punto focal. Describe la información que transmite la imagen y revisa el recorte en el tema.
2. Crea una carpeta para almacenar y colecciones para reutilizar. Un archivo puede estar en una sola carpeta como máximo y en varias colecciones. Al subirlo con un grupo seleccionado se añade a ese grupo. Eliminar el grupo conserva los archivos.
3. Filtra por nombre, texto alternativo o pie de imagen. Selecciona hasta 20 archivos editables para una acción por lotes. Cambiar de página o filtro borra la selección. Los cambios de carpeta conservan las URL públicas existentes.

## Duplicados y variantes

El filtro de duplicados compara los bytes originales. Las imágenes recodificadas pueden parecer idénticas y tener huellas distintas. Revisa las referencias en páginas existentes antes de eliminar una copia. Las variantes WebP se generan en segundo plano. Haz una copia de seguridad de la carpeta de cargas y ejecuta lo siguiente desde `core/api` para imágenes antiguas.

```sh
python scripts/generate_media_variants.py
```

Si una imagen antigua devuelve 404, comprueba `UPLOADS_DIR` y la ruta del proxy `/uploads/`. Revisa el traslado propuesto con `python scripts/migrate_uploads.py --dry-run` antes de mover los archivos antiguos.

## Modera los comentarios de los lectores

Activa `commentsEnabled` en la configuración del sitio y abre una entrada publicada en Default. Envía un comentario de prueba desde una ventana privada. Un moderador con `comments:moderate` lo revisa antes de que se muestre al público. Comprueba que los comentarios pendientes sigan ocultos. Mantén las conversaciones internas sobre campos en el [flujo editorial](content.md).

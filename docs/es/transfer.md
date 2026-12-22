# Importaciones y entorno de pruebas

## Prepara un lote pequeño

Abre `/transfer` en una sesión de usuario con `content:write`. En WordPress exporta entradas o páginas en formato WXR desde Herramientas → Exportar. El ejemplo de `examples/studio/wordpress-demo.xml` contiene dos registros. Ambos se importan como borradores aunque uno estuviera publicado en WordPress. También puedes usar CSV en UTF-8 o un array JSON.

```csv
type,slug,title,body,excerpt
post,summer,Summer,"<p>Our garden is open.</p>",News
page,services,Services,What we do,
```

```json
[{ "type": "page", "slug": "team", "fields": { "title": "Team", "body": "About us" } }]
```

Rellena el título, el cuerpo y los demás campos obligatorios del esquema de destino. Cada archivo debe ocupar menos de 2 MiB, con un máximo de 200 registros contando las filas omitidas y 120 000 caracteres por campo. Divide las exportaciones grandes por fecha.

## Revisa la vista previa

1. Comprueba el texto depurado y las direcciones. El asistente conserva el formato básico y elimina atributos, scripts, imágenes incrustadas y destinos de enlaces. Restaura los archivos multimedia y enlaces manualmente. Autores, comentarios, programaciones, credenciales y taxonomías requieren un plan de migración aparte.
2. Resuelve conflictos, selecciona las filas deseadas e importa. Confirma los registros nuevos en Contenido, revisa sus traducciones y publica por separado. Si el destino cambió entre la vista previa y la importación, repite la vista previa.

## Prepara los cambios seleccionados

En `/sandbox`, limita la selección a 1–1000 registros. Crea una copia, edita campos o bloques, compara las rutas modificadas y previsualiza. Los servicios conectados de Studio pueden seguir mostrando datos en vivo. La copia abarca el contenido seleccionado y no sirve como copia de seguridad completa del servidor.

Aprueba los cambios, revisa las direcciones de destino y aplica solo los elementos seleccionados con `content:publish`. Los registros publicados se actualizan en el sitio y los borradores siguen siendo borradores. Resuelve los conflictos con la versión actual antes de reintentar. Eliminar el entorno de pruebas no deshace los cambios aplicados. Usa el [historial de revisiones](content.md) para revertirlos.

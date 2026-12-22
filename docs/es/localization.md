# Traducción y publicación del manual

## Fuente de referencia

`docs/manual.json` enumera los identificadores de capítulos en orden de lectura y los diez idiomas registrados. `en` y `ru` están publicados. El árabe (`ar`) se lee de derecha a izquierda. Los demás idiomas publicados son `de`, `es`, `fr`, `hi`, `ja`, `pt` y `zh`. Añadir un idioma aquí solo afecta al manual. Las traducciones de la aplicación y el contenido del CMS tienen flujos separados.

Edita el archivo Markdown en UTF-8 de cada carpeta publicada. Conserva nombre de archivo, jerarquía de encabezados, listas, dimensiones de tablas, identificadores en línea, bloques de código y enlaces relativos. Traduce el texto y las etiquetas de enlaces. Mantén los comandos ejecutables y los ejemplos sin credenciales. Registra cada página nueva en el manifiesto y añádela al `README.md` de cada idioma.

## Prepara otro idioma

Primero registra en el manifiesto un código libre de dos letras, el nombre del idioma, la dirección del texto y las etiquetas de navegación. El ejemplo supone que registraste italiano (`it`) y aún no lo publicaste. Ejecuta el comando en la raíz para crear un borrador desde el inglés. No sobrescribe traducciones existentes.

```sh
python tools/docs.py init it
```

1. Traduce cada capítulo de `docs/it`, incluido el índice. Quita la marca de pendiente solo tras revisar cada página. Conserva las URL, las letras de identificadores y las rutas de archivos. Comprueba en móvil los formularios, texto bidireccional, desplazamiento en tablas y copia de código.
2. Revisa las seis etiquetas del idioma en `navigation` por orden de uso. Corresponden al campo de búsqueda, una consulta de ejemplo, el mensaje sin resultados, los enlaces anterior y siguiente y los avisos de terceros. Añade el idioma a `published` en el manifiesto. Hasta entonces no aparece en el selector sin conexión. Pide a alguien que domine ambos idiomas que compare instrucciones, restricciones, advertencias y valores numéricos. Las pruebas estructurales no evalúan la calidad de la traducción.
3. Al cambiar rutas o ajustes de API activa el entorno virtual de la API y regenera `routes.md`. El generador crea la referencia para cada idioma publicado. Añade los encabezados y descripciones traducidos del idioma nuevo a `tools/reference.py` antes de publicarlo. Revisa los identificadores nuevos en todos los idiomas antes de integrar los cambios.

```sh
python tools/reference.py
python tools/reference.py --check
python tools/docs.py check
python -m unittest discover -s tools/docs_tests
pnpm docs:build
```

## Publica y verifica

Abre `dist/docs/index.html` sin conexión a la red. Busca una ruta de API, cambia el idioma de la página y avanza al siguiente capítulo. Prueba el modo oscuro y la navegación por teclado. El [flujo de publicación](releases.md) empaqueta el manual por separado. Sincroniza también la presentación del proyecto en la raíz, la política de seguridad y las guías de contribución.

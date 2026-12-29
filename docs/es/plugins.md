# Desarrollo y despliegue de plugins

## Empieza con dos ejemplos

El proceso independiente `core/plugin-host` carga módulos de JavaScript y Python y atiende solicitudes de la API. Los módulos se ejecutan con los permisos de la cuenta de servicio. Revisa código y dependencias antes de iniciarlo. Usa un sitio de prueba con el tipo de contenido estándar `post`.

1. En la raíz del repositorio instala las dependencias y activa el entorno Python. En un terminal privado genera un valor aleatorio de `PLUGIN_HOST_SECRET` para el laboratorio, por ejemplo con el siguiente comando. Pasa el valor a ambos procesos por sus entornos. No incluyas el secreto en commits ni registros.

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

2. Define `PLUGIN_HOST_URL=http://127.0.0.1:8030` en el entorno de la API. Reiníciala tras configurar ambos valores. Si el sitio funciona sin plugins, deja las dos variables sin definir. Consulta [configuración](configuration.md).
3. Usa un directorio nuevo para los dos ejemplos revisados. Ejecuta los siguientes comandos de PowerShell en la raíz con `PLUGIN_HOST_SECRET` ya definido en ese terminal. En ejecuciones posteriores elige otro directorio sin usar.

```powershell
pnpm turbo run build --filter=@mdhaps/plugin-host
$lab = New-Item -ItemType Directory -Path ./plugin-lab
Copy-Item -Recurse examples/plugins/seo,examples/plugins/reading-time -Destination $lab.FullName
$env:PLUGINS_DIR = $lab.FullName
$env:PLUGIN_PYTHON = (Get-Command python).Source
$env:MDHAPS_API_URL = 'http://127.0.0.1:8020/api'
$env:NODE_ENV = 'development'
node core/plugin-host/dist/index.js
```

4. En otro terminal comprueba `GET http://127.0.0.1:8030/health`. Como administrador abre Plugins, selecciona Sincronizar con el servidor y activa `seo` y `reading-time`. Recarga el panel para actualizar las funciones disponibles. Reinicia el servicio y sincroniza cada vez que cambien archivos de plugins.

## Verifica el resultado

- Guarda un borrador con título y un párrafo en `body`. Deja `meta_title` y `meta_description` en blanco. El plugin SEO rellena los campos vacíos y conserva el texto introducido a mano. Tras configurar `siteUrl`, solicita `GET /api/ext/seo/sitemap.xml` mediante la API del CMS. Confirma que no aparezcan direcciones de borradores.
- El ejemplo Python escribe `meta.reading_minutes`. Asigna a `maxWords` un valor positivo pequeño e intenta guardar una entrada más larga. Debe aparecer un error de validación y conservarse intacta la versión anterior. Vuelve a poner el límite a cero.
- La ruta de estimación requiere una sesión de editor. En Bash asigna a `MDHAPS_TOKEN` el token de acceso de usuario obtenido según la [guía de la API](api.md). A la velocidad predeterminada, el resultado indica tres palabras y un minuto.

```bash
curl -fsS http://127.0.0.1:8020/api/ext/reading-time/estimate \
  -H "Authorization: Bearer $MDHAPS_TOKEN" \
  -H "Content-Type: application/json" -d '{"text":"One two three"}'
```

## Catálogo de ejemplos

El directorio `examples/plugins` contiene los ejemplos revisados de la tabla siguiente. Cada carpeta incluye un `README.md` con los pasos de instalación, los ajustes y los límites. Copia las carpetas necesarias en `PLUGINS_DIR`, luego reinicia el servicio, sincroniza y activa los plugins como se describe arriba. Los botones de los editores y de la biblioteca de medios aparecen tras recargar el panel de administración y requieren permisos de editor. Los ejemplos en Python se ejecutan con el intérprete de `PLUGIN_PYTHON`.

| Plugin              | Entorno    | Dónde funciona                                                  | Qué hace                                                                                                                                                                           |
| ------------------- | ---------- | --------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `ai-assistant`      | JavaScript | Editor de contenido, Editor de traducción, Biblioteca de medios | Propone traducciones, reescrituras, textos SEO y Open Graph y descripciones de imágenes mediante Ollama o una API compatible con OpenAI. Una persona revisa y guarda el resultado. |
| `atom`              | JavaScript | `GET /api/ext/atom/feed.xml`                                    | Sirve un canal Atom 1.0 con las 20 últimas entradas publicadas.                                                                                                                    |
| `brand-dictionary`  | JavaScript | Editor de contenido                                             | Comprueba el texto con los términos de marca preferidos sin modificar el borrador.                                                                                                 |
| `image-palette`     | JavaScript | Biblioteca de medios                                            | Encuentra los dos colores más frecuentes de una imagen y los copia como códigos HEX.                                                                                               |
| `indexnow`          | JavaScript | Tras publicar, modificar y retirar de publicación               | Comunica a los buscadores mediante IndexNow la dirección de una entrada que ha cambiado.                                                                                           |
| `json-feed`         | JavaScript | `GET /api/ext/json-feed/feed.json`                              | Sirve un canal JSON Feed 1.1 con las 20 últimas entradas publicadas.                                                                                                               |
| `json-ld`           | JavaScript | `GET /api/ext/json-ld/post/:slug`                               | Sirve el marcado schema.org Article en JSON-LD de una entrada publicada: título, fechas, autor e imagen.                                                                           |
| `markdown-export`   | Python     | Editor de contenido                                             | Descarga el artículo actual como Markdown sin guardar cambios.                                                                                                                     |
| `photo-redaction`   | JavaScript | Biblioteca de medios                                            | Cubre las zonas seleccionadas con rectángulos negros opacos en una nueva copia PNG.                                                                                                |
| `photo-studio`      | JavaScript | Biblioteca de medios                                            | Crea una portada 16:9, una miniatura cuadrada y una copia WebP en la biblioteca de medios.                                                                                         |
| `reading-time`      | Python     | Al guardar, `POST /api/ext/reading-time/estimate`               | Escribe `meta.reading_minutes` en las entradas y puede imponer un límite de palabras.                                                                                              |
| `rss`               | JavaScript | `GET /api/ext/rss/feed.xml`                                     | Sirve un canal RSS 2.0 con las 20 últimas entradas publicadas.                                                                                                                     |
| `seo`               | JavaScript | Al guardar, `GET /api/ext/seo/sitemap.xml`                      | Rellena los campos vacíos `meta_title` y `meta_description` de las entradas y sirve el mapa del sitio.                                                                             |
| `text-stats`        | JavaScript | Editor de contenido                                             | Cuenta las palabras o los caracteres de cada campo de texto sin modificar el borrador.                                                                                             |
| `translation-check` | Python     | Editor de traducción                                            | Encuentra números y marcadores que faltan en cada campo traducido.                                                                                                                 |
| `typographer`       | Python     | Editor de contenido                                             | Muestra una vista previa de comillas y rayas rusas sin editar el texto original.                                                                                                   |
| `utm-builder`       | JavaScript | Editor de contenido                                             | Crea enlaces de campaña con etiquetas UTM sin modificar el borrador.                                                                                                               |
| `watermark`         | JavaScript | Biblioteca de medios                                            | Guarda una copia WebP firmada en la biblioteca de medios y conserva el original sin cambios.                                                                                       |

## Escribe un plugin

Para crear una base en JavaScript, ejecuta el generador interactivo. Crea una carpeta en el directorio actual. Copia la carpeta revisada a `PLUGINS_DIR`. Consulta los tipos en `packages/plugin-api` y una implementación en `examples/plugins/seo`.

```bash
pnpm --filter create-cms-plugin build
node packages/create-cms-plugin/dist/index.js
```

En Python crea una carpeta llamada `title-check` con estos dos archivos. El nombre debe coincidir con `slug`. Elige un intérprete con las dependencias del plugin ya instaladas.

`plugin.json`

```json
{
  "name": "Title check",
  "slug": "title-check",
  "version": "1.0.0",
  "runtime": "python",
  "main": "index.py"
}
```

`index.py`

```python
def check(draft, ctx):
    title = draft["fields"].get("title") or ""
    if draft["contentType"] == "post" and len(title.strip()) < 3:
        ctx.reject("A longer title is required.")

hooks = {"content.beforeSave": check}
```

Prueba un título de dos letras y otro más largo. El primer guardado debe fallar con `422`. Un hook previo al guardado puede devolver sustituciones de `fields` y `meta`. Al sustituir, conserva los valores ajenos al cambio. La API controla `slug` y `status`. Mantén breve el hook porque se ejecuta en la transacción de guardado. Para integraciones independientes tras confirmar la transacción usa [webhooks](api.md).

## Empaqueta y aprueba una versión

1. Revisa el código antes de empaquetarlo. La validación ejecuta el módulo. Por defecto la herramienta usa `examples/plugins`. Indica otro directorio padre con `--source`. Incluye explícitamente scripts y datos adicionales en `releaseFiles`. Mantén las credenciales fuera del archivo.

```bash
python core/plugin-host/package_plugin.py plugin-reading-time-v1.0.0
python core/plugin-host/test_package.py
```

2. En versiones firmadas de GitHub, verifica la suma de comprobación, el emisor y la identidad del flujo de trabajo antes de extraer. Sustituye los valores por el repositorio y la versión de confianza. Ejecuta en el directorio con los tres archivos descargados.

```bash
repo=spbmolot/MDHAPS-CMS
tag=plugin-reading-time-v1.0.0
sha256sum -c "$tag.zip.sha256"
cosign verify-blob --bundle "$tag.zip.bundle" \
  --certificate-identity "https://github.com/$repo/.github/workflows/plugin-release.yml@refs/tags/$tag" \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com "$tag.zip"
```

3. Detén el servicio y copia la carpeta verificada. Con `NODE_ENV=production` enumera las versiones exactas aprobadas en `PLUGINS_DIR/approved.json`. Incluye solo plugins revisados. Un array vacío desactiva todos los plugins. La lista verifica identidad y versión, así que limita la escritura a la cuenta de despliegue.

```json
[{ "slug": "reading-time", "version": "1.0.0" }]
```

4. Reinicia, sincroniza, activa y prueba un borrador antes de publicar. Si una validación obligatoria configurada no se puede ejecutar, el guardado puede devolver `503`. Comprueba el registro del servicio, la versión aprobada, el secreto compartido y el intérprete. Para revertir, restaura juntos el directorio anterior de plugins y sus aprobaciones, reinicia y sincroniza de nuevo.

## Compatibilidad de temas y extensiones

Antes del despliegue envíe el manifiesto completo a `POST /api/themes/check-compatibility` o `POST /api/plugins/check-compatibility`. Recibirá versiones y funciones disponibles. Si obtiene `409 extension_incompatible`, corrija los requisitos o elija una versión compatible. Estos ejemplos corresponden a un tema y a un complemento.

```json
{
  "requires": {
    "cms": ">=1.8.0 <2.0.0",
    "api": ">=1.8.0 <2.0.0",
    "sdk": ">=1.0.0 <2.0.0",
    "capabilities": ["content", "i18n", "forms", "previewRoutes"]
  }
}
```

```json
{
  "requires": {
    "cms": ">=1.8.0 <2.0.0",
    "api": ">=1.8.0 <2.0.0",
    "pluginApi": ">=1.2.0 <2.0.0",
    "capabilities": ["hooks", "python"]
  }
}
```

Use versiones estables `x.y.z`. Se admiten `=`, `>`, `>=`, `<`, `<=`, `^` y `~`. Deben cumplirse todas las condiciones separadas por espacios. Declare solo las funciones necesarias de la lista para su tipo.

```text
theme   content i18n pageBlocks forms previewRoutes menus
plugin  hooks routes adminActions contentTypes fields python settings
```

Los manifiestos antiguos sin `requires` y las claves `mdhapsVersion` y `requires.mdhaps` siguen siendo válidos. Al actualizar, pase la restricción a `requires.cms`, añada los rangos verificados, incremente la versión del complemento y actualice `approved.json`. Pruebe la sincronización y el guardado de borradores antes de pasar a producción.

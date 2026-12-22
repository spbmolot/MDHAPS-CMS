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

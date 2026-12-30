# Creación y cambio de temas

## Elige la interfaz

Un tema es una aplicación Next.js con un manifiesto `theme.json`. El proceso del sitio sirve las páginas. La API lee el manifiesto activo para validar funciones. Elegir un tema en el panel cambia la configuración. Despliega aparte la interfaz correspondiente y dirige el tráfico a ella.

Para un sitio nuevo con Studio, define `MDHAPS_THEME=studio`. El valor inicial es `default`. Los ejemplos requieren una base de datos y un directorio de configuración vacíos. Las actualizaciones mantienen el tema. El instalador comprueba el tema activo de la API y contrasta la versión, los idiomas y los bloques en ejecución con el manifiesto.

| Tema    | Ubicación        | Puerto local | Bloques de página                                                                                      |
| ------- | ---------------- | ------------ | ------------------------------------------------------------------------------------------------------ |
| Default | `themes/default` | `3010`       | `hero`, `features`, `text`, `gallery`, `stats`, `faq`, `quote`, `steps`, `pricing`, `container`, `cta` |
| Studio  | `themes/studio`  | `3012`       | `hero`, `service_grid`, `stats`, `faq`, `quote`, `steps`, `pricing`, `container`                       |

Cada `container` admite entre 1 y 12 secciones en la lista `blocks`. Se permite un nivel adicional de contenedores. Mantenga `hero` y `service_grid` en el nivel superior. Estas reglas también se aplican a las traducciones.

Default incluye blog, páginas de contenido y búsqueda. Studio es un catálogo de servicios con perfiles de especialistas y consultas. Ambos ofrecen diez idiomas de interfaz. Los diccionarios proporcionan las etiquetas y el CMS el contenido traducido. Si la interfaz cambia de idioma y un artículo sigue en el original, revisa el [flujo de traducción](translations.md).

## Ejecuta Default localmente

Parte de una API inicializada en `8020`. Tras instalar las dependencias, ejecuta estos comandos en la raíz del repositorio. En Windows usa la letra de unidad en mayúscula. Los scripts del paquete eligen webpack.

```bash
pnpm --filter @mdhaps/sdk build
pnpm --filter @mdhaps/theme-default dev
```

Publica una página estándar, abre su URL localizada y revisa el título, los enlaces y los archivos multimedia. Solicita `/api/theme-runtime` al proceso del tema. Sus campos `theme`, `version`, `locales`, `reservedSlugs` y `pageBlocks` describen la compilación real.

- Antes de compilar, define `NEXT_PUBLIC_API_URL` con el origen accesible al navegador sin `/api`. El código compilado del navegador conserva este valor. Vuelve a compilar el tema si cambia.
- Al arrancar, define `MDHAPS_API_URL` con la dirección del lado del servidor, incluido `/api`. Excluye direcciones privadas y credenciales de la configuración del navegador.
- Para actualizaciones inmediatas en Default, apunta `THEME_REVALIDATE_URL` en la API a la ruta `/api/revalidate` del tema. Configura el mismo secreto privado `REVALIDATE_SECRET` en ambos servicios. Al publicar, la API verifica la ruta contigua de ejecución. Consulta [configuración](configuration.md).

## Prueba Studio de forma aislada

La demostración repetible más rápida usa instalaciones desechables de la API. Activa el entorno Python, instala las dependencias del proyecto y ejecuta estos comandos desde la raíz. La prueba importa el ejemplo, ejecuta un tema compilado y comprueba páginas reales en Chromium. Simula las respuestas del perfil.

```bash
pnpm --filter @mdhaps/codegen build
node examples/studio/types.mjs --check
pnpm --filter @mdhaps/theme-studio build
pnpm exec playwright install chromium
python examples/studio/smoke.py
```

Para una demostración persistente, usa una API vacía en `8021` con base de datos, configuración, cargas y secretos propios. Autoriza el origen del navegador en los ajustes de la API. Inicia Studio desde la raíz del repositorio en otro terminal.

```powershell
$env:NEXT_PUBLIC_API_URL = 'http://127.0.0.1:8021'
pnpm --filter @mdhaps/theme-studio build
$env:MDHAPS_API_URL = 'http://127.0.0.1:8021/api'
pnpm --filter @mdhaps/theme-studio start
```

Studio obtiene contenido en cada solicitud. En la API, apunta `THEME_RUNTIME_URL` a `http://127.0.0.1:3012/api/theme-runtime`. Deja `THEME_REVALIDATE_URL` sin definir en esta instalación. Comprueba que la respuesta de ejecución identifique Studio. Pon el token de acceso del administrador de destino en `MDHAPS_TOKEN`. Desde `core/api` ejecuta cada comando de vista previa, revisa el plan y solo entonces ejecuta su equivalente con `--apply`. En un destino limpio se publican seis registros de ejemplo y 54 traducciones.

```bash
python -m scripts.site_bundle import ../../examples/studio/site.json --url http://127.0.0.1:8021 --content ../../examples/studio/content.json
python -m scripts.site_bundle import ../../examples/studio/site.json --url http://127.0.0.1:8021 --content ../../examples/studio/content.json --apply
python ../../examples/studio/translations.py --url http://127.0.0.1:8021
python ../../examples/studio/translations.py --url http://127.0.0.1:8021 --apply --set-source-ru
```

La opción `--set-source-ru` cambia el idioma predeterminado de todo el sitio. Úsela solo en la demostración con originales en ruso. Indique el plazo mínimo común en `minimum_weeks` y el especialista en `specialist`. Para plazos sin un número de semanas, traduzca `duration`.

Comprueba `/services/house` y `/specialists/vera`, cambia a árabe y prueba el formulario de consulta en un entorno de entrega aislado. Omite `--content` al volver a importar perfiles para evitar conflictos con direcciones existentes.

## Desarrolla y despliega una variante

1. Copia un tema existente en una carpeta nueva de `themes/`, excluyendo compilaciones, dependencias y archivos de entorno. Usa un nombre de paquete y un identificador de carpeta únicos. Actualiza manifiesto, ruta de ejecución, scripts y puerto. Asegúrate de que la API pueda ver la carpeta mediante `THEMES_DIR`.
2. Implementa cada bloque declarado en el renderizador, reserva las rutas fijas de la aplicación y actualiza los diccionarios. Compara el resultado con el [editor visual](visual-editor.md). Genera tipos con la [guía de la API](api.md). Prueba una traducción larga en móvil, una ausente y un registro enlazado sin publicar.
3. Comprueba que una dirección inexistente devuelva HTTP 404. Evita `loading.tsx` en niveles superiores a rutas que llaman a `notFound()`, pues la transmisión puede haber enviado ya HTTP 200. Excluye las vistas previas de borradores de las cachés públicas.
4. Haz una copia de seguridad del sitio. Despliega primero el renderizador nuevo en un puerto libre, verifica sus funciones y cambia a la vez los ajustes y las rutas del proxy. Conserva la compilación anterior y su configuración para revertir el cambio. Un rechazo al publicar puede indicar que el renderizador desplegado no admite un bloque solicitado.

Ambos temas usan los idiomas activos entre los diez integrados. Compruebe la URL sin prefijo para el idioma principal. Si falta una traducción, revise el original y `canonical`. Incluya en `hreflang` solo versiones publicadas disponibles. Indique la dirección pública en `NEXT_PUBLIC_SITE_URL`. Compare títulos y enlaces antes de publicar una traducción y después de retirarla.

## Primer sitio con el generador

Desde la raíz del repositorio elija una agencia `agency`, una revista `journal` o un catálogo con consultas `catalog`. Use una carpeta nueva. Añada `--javascript` para JavaScript o `--no-tailwind` para CSS puro.

```bash
pnpm --filter create-cms-theme build
node packages/create-cms-theme/dist/index.js --defaults my-site --starter agency
cd my-site
pnpm install --ignore-workspace
pnpm dev
```

Abra `/ru/services` en el puerto 3000. Sin API se usan ejemplos locales y no se envían consultas. Detenga el servidor. Use una instalación de prueba vacía con Redis y sin revisión obligatoria. En la terminal defina `MDHAPS_API_URL` con el sufijo `/api` y un token temporal de administrador en `MDHAPS_TOKEN`. Fuera del equipo local use HTTPS.

```bash
pnpm cms:check
pnpm cms:apply
```

El primer comando verifica `theme.json`, permisos y conflictos sin escribir. El segundo crea modelos, traducciones y un formulario y publica ejemplos. Guarde `.mdhaps-starter.json` fuera de Git para continuar o limpiar. Quite el token. Conserve la dirección de la API y defina el origen público en `MDHAPS_SITE_URL`.

```bash
pnpm lint
pnpm build
pnpm start
```

Las páginas se generan bajo demanda. Guarde los ajustes, vacíe `THEME_REVALIDATE_URL`, apunte `THEME_RUNTIME_URL` a `/api/theme-runtime` de la nueva versión y reinicie la API antes de activar. Para aplicar límites por IP dirija `/api/public/forms/` a la API mediante un proxy de confianza.

Publique un servicio con una dirección nueva. Para la revista compruebe `/ru/articles` y para el catálogo `/ru/products`. Pruebe el cambio de idioma en el móvil, el título, `canonical`, la respuesta 404 y la recepción de una consulta. Coloque el manifiesto en `themes/my-site/` en el servidor de la API, active el tema y dirija el tráfico al proceso verificado. Al actualizar, incremente la versión del manifiesto y repita la comprobación antes del cambio.

Para limpiar el mismo sitio de prueba restablezca temporalmente el token y ejecute `pnpm cms:remove`. Revise los elementos omitidos. Se conservan el contenido editado o referenciado, los modelos, los idiomas, el formulario y las consultas. Prepare primero su propia portada.

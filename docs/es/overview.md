# MDHAPS de un vistazo

**`2.0.0-rc.1` es una versión candidata. Usa solo una copia de prueba aislada. Conserva el código anterior, haz una copia de seguridad de los datos y prueba la reversión antes de actualizar.**

[MIT](../../LICENSE) · [GitHub](https://github.com/spbmolot/MDHAPS-CMS)

**Molotilo Digital Headless CMS** combina una API de contenido en FastAPI con un espacio de trabajo editorial en Next.js y dos temas, Default y Studio. Puedes gestionar una sola publicación o instalaciones independientes para distintos clientes.

[Lee el manual](README.md) · [Instalación en el servidor](production.md) · [Archivos de distribución](releases.md) · [Avisos de terceros](../../THIRD_PARTY_NOTICES.md)

## Ejecución local

Usa Node.js 24.24.0, pnpm 8.15.0, Python 3.12 y Docker con Compose para Redis. En Windows abre PowerShell en una ruta con la letra de unidad en mayúscula. Verifica la suma de comprobación del archivo local y extráelo en un directorio nuevo. Empieza en el directorio superior. Comprueba que `package.json` indique `2.0.0-rc.1`.

```sh
cd mdhaps-2.0.0-rc.1
node -p "require('./package.json').version"
node install.js --check
node install.js
node start.js --check
node start.js
```

Cuando se solicite, introduce tu propio correo y contraseña de administrador. El instalador crea el entorno Python, instala los paquetes del archivo de bloqueo del espacio de trabajo, prepara la configuración local y aplica las migraciones de la base de datos. Consulta la [guía de automatización](installation.md) para usar `node install.js --yes`, un Redis existente o PostgreSQL. Mantén todos los secretos fuera de Git.

| Servicio                      | Dirección local                                |
| ----------------------------- | ---------------------------------------------- |
| Administración                | [http://127.0.0.1:3011](http://127.0.0.1:3011) |
| Tema predeterminado           | [http://127.0.0.1:3010](http://127.0.0.1:3010) |
| Estado de la API              | [Estado](http://127.0.0.1:8020/api/health)     |
| API interactiva en desarrollo | [OpenAPI](http://127.0.0.1:8020/docs)          |

## Por dónde empezar

- [Publica tu primera página](first-site.md), crea diseños con el [editor visual](visual-editor.md) y revisa las [traducciones](translations.md).
- Añade [formularios](forms.md), [búsqueda](search.md) y [analítica](analytics.md). La búsqueda requiere Meilisearch y la analítica requiere ClickHouse.
- Comprueba [enlaces y SEO](seo.md), [traslada contenido](transfer.md) y gestiona [sitios de clientes](fleet.md).
- Conecta un [cliente headless](api.md), crea [temas](themes.md) y añade [plugins](plugins.md).

## Compilación y verificación

Usa una copia de trabajo con las dependencias instaladas y Python 3.12 en PATH. El comando `pnpm docs:build` crea el manual sin conexión con función de búsqueda en `dist/docs/index.html`. El paquete de código fuente se genera a partir de los archivos confirmados en `HEAD`.

```sh
pnpm lint
pnpm type-check
pnpm test
pnpm build
pnpm docs:build
pnpm credits:check
pnpm release:build
pnpm release:verify
```

## Actualizar a MDHAPS 2.0.0-rc.1

El paso de `1.3.1` a `2.0.0-rc.1` requiere la migración `032`. Actualiza la API, el panel de administración y el tema activo a la vez. Cambia la forma de comparar las traducciones en PostgreSQL. La migración deja intactas las páginas existentes. Consulta la [guía de traducciones](translations.md).

Si actualizas desde 1.9.1 o `2.0.0-beta.2`, migra la base de datos de `031` a `032`. Los temas Default y Studio de la versión candidata admiten el intervalo de CMS y API `>=1.8.0 <2.1.0`. La compatibilidad se comprueba con el contrato `2.0.0`. Repite la [comprobación previa](releases.md) con tus propios temas y complementos.

La rama `maintenance/1.9` ofrece la versión de transición `1.9.1` con verificación de los archivos de respaldo y revisión `031` de la base de datos. Guarda el código junto a la copia del sitio. Desde `2.0.0-beta.3` se mantiene la revisión `032`. Para volver atrás, restaura juntos los datos y el código correspondiente.

Prueba la candidata en copias aisladas. La versión estable 2.0 requiere autorización de cada titular y 30 días de observación por proyecto. Comprueba las consultas y el CRM en un sitio de servicios, la aprobación y publicación en un medio, y la importación y búsqueda en un catálogo. Resuelve los fallos críticos, las pérdidas de datos y las discrepancias sin explicar antes de publicar. Aún no se ha fijado el periodo de soporte de 1.x.

Antes de actualizar un sitio, [haz una copia de seguridad y prueba la restauración](recovery.md). Al [actualizar el servidor](production.md), usa la API, el panel de administración y el tema activo de la misma versión. Al pasar de `1.0.1` a `1.2.0`, la base de datos cambia de la revisión `027` a la `028`. Una tabla nueva vincula los borradores con sus fuentes. Volver al esquema anterior elimina esos vínculos, pero conserva los borradores y los archivos subidos.

Al actualizar de `1.2.0` a `1.3.1`, la base de datos se mantiene en la revisión `028`. Actualiza las dependencias de la API con `core/api/requirements.txt` para instalar `dnspython`. Si usas un cliente de importación propio, envía `rights: true` tanto para la vista previa como para la importación. Añade `confirm: true` al crear los borradores tras la revisión.

Prueba un conjunto de páginas en el [editor visual](visual-editor.md). Al guardar los estilos globales, se aplican de inmediato a todo el tema. El [asistente de importación](transfer.md) permite revisar las direcciones y crear borradores para publicarlos por separado.

## Comunidad y licencias

Puedes usar MDHAPS gratis bajo la [licencia MIT](../../LICENSE), incluso con fines comerciales. Conserva los avisos de derechos de autor y licencia cuando distribuyas copias o partes sustanciales. Las dependencias mantienen sus propias condiciones. Consulta [atribución y repositorios de origen](../../THIRD_PARTY_NOTICES.md).

[Contribuye](contributing.md) · [Informa de un problema de seguridad en privado](security.md) · [Traduce el manual](localization.md)

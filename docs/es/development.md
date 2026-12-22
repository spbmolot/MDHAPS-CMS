# Desarrollo y pruebas

## Mapa del proyecto

| Ruta | Dónde hacer cambios |
| -------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| `core/api/app` | FastAPI. Registro de rutas en `api/routes.py`, lógica de negocio en `services`, modelos y consultas en `db` |
| `core/api/alembic/versions` | Migraciones ordenadas para SQLite y PostgreSQL |
| `core/admin` | Interfaz editorial, páginas Next.js, traducciones y cliente de sesión |
| `themes/default`, `themes/studio` | Dos temas públicos con un modelo de contenido común |
| `core/plugin-host`, `examples/plugins` | Servicio de extensiones y plugins de ejemplo en JavaScript y Python |
| `packages` | SDK, bloques, formularios, ajustes visuales, herramientas de temas, plugins y generadores de proyectos |
| `tests`, `core/api/tests` | Pruebas de extremo a extremo, seguridad, carga, compatibilidad y API |
| `deploy`, `infra` | Instalación, actualizaciones, recuperación, supervisión y configuración del proxy |
| `tools`, `docs` | Referencias generadas, traducciones del manual, atribución y versiones |

## Prepara la estación de trabajo

Usa un clon Git para contribuir. Instala Node.js 24 desde 24.24.0, pnpm 8.15.0 y Python 3.12. El acceso local requiere Redis. Prepara Docker Compose o configura una instancia de Redis aparte según la [guía de instalación](installation.md). En Windows abre el proyecto con la letra de unidad en mayúscula, por ejemplo `D:\Projects\MDHAPS-CMS`. Mezclar mayúsculas y minúsculas en esa letra puede duplicar los módulos Next.js.

```sh
git clone https://github.com/spbmolot/MDHAPS-CMS.git
cd MDHAPS-CMS
git switch -c feature/editor-preview
node install.js --check
node install.js
pnpm exec husky
```

El instalador compila el SDK, crea `.venv` y configura la API. Activa ese entorno en cada terminal que ejecute Python. En Linux ejecuta este comando.

```bash
source .venv/bin/activate
```

En PowerShell usa el comando de activación de Windows.

```powershell
.\.venv\Scripts\Activate.ps1
```

Desde la raíz, instala las dependencias de pruebas, comprueba los puertos libres e inicia las aplicaciones.

```sh
python -m pip install -r core/api/requirements-dev.txt
node start.js --check
node start.js
```

Comprueba el [panel](http://127.0.0.1:3011), el [tema predeterminado](http://127.0.0.1:3010) o [Studio](http://127.0.0.1:3012) y la [disponibilidad editorial](http://127.0.0.1:8020/api/health/editorial). El iniciador arranca la API y dos aplicaciones Next.js con webpack. El tema se elige según `config/theme-settings.json`. Reinicia el proceso tras editar código Python. Usa `Ctrl+C` para detener las aplicaciones. Redis funciona aparte. Para servicios opcionales consulta [búsqueda](search.md) y [plugins](plugins.md).

## Modifica una función

1. Empieza con una prueba que reproduzca el problema. Para cambios de API cubre accesos autorizados y no autorizados, entradas incorrectas y reintentos. En el editor considera guardados simultáneos en dos pestañas y cambios de idioma.
2. Registra la ruta FastAPI con controles de permisos. En administración usa `apiFetch` de `core/admin/lib/api.ts`. Este cliente envía cookies y renueva la sesión. Pon las tareas de sincronización en cola en la misma transacción que los cambios de contenido.
3. Para modelos compartidos actualiza SDK, ambos temas y ejemplos. Visita directamente una página inexistente y confirma el estado HTTP 404 real. En controles nuevos comprueba etiquetas largas, diseño móvil, navegación por teclado y dirección del texto árabe.
4. Actualiza a la vez todos los idiomas publicados del manual. Ejecuta `pnpm docs:reference` tras modificar rutas o ajustes de la API. Para dependencias nuevas revisa permisos y créditos con la [guía de licencias](licensing.md). Para añadir idiomas consulta [localización](localization.md).

## Migraciones

Usa una base de desarrollo aparte. Prepara una base vacía en la revisión actual antes de cambiar modelos. Tras el cambio ejecuta estos comandos desde `core/api`. Sustituye el título de migración del ejemplo. Revisa el archivo generado, las transformaciones de datos y la reversión antes de aplicarla.

```sh
alembic revision --autogenerate -m "add editorial preview"
```

Usa `op.batch_alter_table` para cambios de columnas. Condiciona los índices exclusivos de PostgreSQL al dialecto. Mantén operativas la actualización y la reversión y repite la verificación en cada motor con una `DATABASE_URL` independiente. Genera la revisión una sola vez.

```sh
alembic upgrade head
alembic check
python -m pytest tests/test_migrations.py -q
```

## Comprobaciones antes de una solicitud de cambios

Detén el iniciador local antes de compilar. La escritura simultánea en `.next` por procesos de desarrollo y compilación puede dañar el resultado. Ejecuta estas comprobaciones en la raíz del repositorio.

```sh
pnpm lint
pnpm type-check
pnpm test
pnpm build
pnpm test:installer
pnpm test:docs
pnpm test:release
pnpm docs:check
pnpm docs:build
python tools/reference.py --check
python tools/credits/generate.py --check
python -m unittest discover -s tools/credits
python -m pytest tests/security -q
```

Ejecuta las pruebas de API desde `core/api`. Para diagnosticar un cambio concreto puedes indicar la ruta de un archivo de pruebas.

```sh
python -m ruff check app scripts tests --select E9,F63,F7,F82
python -m pytest -q -rs
```

**Advertencia.** Las pruebas usan por defecto una base SQLite temporal. Definir `MDHAPS_TEST_DATABASE_URL` permite a las rutinas de prueba borrar y recrear tablas de la base elegida. Las pruebas con `MEILISEARCH_TEST_URL` vacían los índices de prueba. Usa una instancia aparte para `CLICKHOUSE_TEST_HOST` con permiso de crear y borrar bases de prueba. Revisa las pruebas de integración omitidas en el resumen.

Las pruebas de navegador crean contenido y cambian ajustes. Prepara una base de datos, cargas, configuración, Redis, Meilisearch y ClickHouse exclusivos según la tarea `e2e` de [CI](../../.github/workflows/ci.yml). Crea un administrador de prueba y define `E2E_ADMIN_EMAIL` y `E2E_ADMIN_PASSWORD`. Libera los puertos de las aplicaciones. Playwright local puede reutilizar procesos activos. Ejecuta estos comandos en la raíz.

```sh
pnpm exec playwright install chromium
pnpm test:e2e
```

## Diagnostica CI y envía cambios

- Si se detiene la instalación de dependencias, revisa la versión de pnpm y si `pnpm-lock.yaml` coincide con los manifiestos. Tras cambios intencionados, actualiza el archivo de bloqueo con esa versión de pnpm y revisa las diferencias en Git.
- Si compila localmente y falla en CI, revisa mayúsculas y minúsculas en rutas de importación e instala en un clon limpio. Las compilaciones antiguas de paquetes pueden ocultar dependencias ausentes.
- Si falla una prueba de navegador, usa el archivo y la línea del resumen de CI. Reproduce el fallo en local para revisar la primera solicitud fallida. Mantén en privado trazas de Playwright, capturas y datos de sesión. Para fallos de acceso revisa Redis y los orígenes exactos del panel en los ajustes de la API.
- Antes de enviar revisa `git diff --cached` y `git diff --cached --check`. Excluye secretos, copias de seguridad, registros reales, bases de datos y cargas de clientes. Usa Conventional Commits, por ejemplo `fix(admin): keep the preview language`. Las reglas de ámbito están en `.commitlintrc.json`.
- Abre una solicitud de cambios para `master`. Explica el problema, el resultado, las pruebas y los pasos de reversión. Para cambios de interfaz adjunta capturas sin datos personales. En paquetes publicados describe el cambio con `pnpm changeset`. Consulta la [guía de contribución](contributing.md) y las [versiones](releases.md).

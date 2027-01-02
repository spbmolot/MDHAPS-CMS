# Publicación del código fuente y del manual

**`2.0.0-rc.1` es una versión candidata. Use solo una copia de prueba aislada. Conserve el código anterior, haga una copia de seguridad de los datos y pruebe la reversión antes de actualizar.**

## Paso a la versión candidata

La rama `maintenance/1.9` ofrece la versión de transición `1.9.1` con verificación de los archivos de respaldo y revisión `031` de la base de datos. Guarda el código junto a la copia del sitio. Desde `2.0.0-beta.3` se mantiene la revisión `032`. Para volver atrás, restaura juntos los datos y el código correspondiente.

El paso de `2.0.0-beta.2` a `2.0.0-rc.1` requiere la migración `031` → `032`. Actualiza a la vez la API, los procesos en segundo plano y el panel de administración. Comprueba la [copia](recovery.md), la [cola editorial](content.md), las [traducciones](translations.md) y la [preparación del lanzamiento](seo.md) antes de continuar.

La migración `032` indexa las etiquetas de los contenidos existentes y de las traducciones publicadas. El sitio usa el índice para filtrar por etiqueta y encontrar artículos relacionados. Cada cambio de etiquetas actualiza el índice en la misma transacción. Mide la duración de la migración `032` en una copia del sitio. Pausa las escrituras durante la actualización y reserva espacio en disco para la copia de seguridad y el índice de etiquetas.

## Qué descargar

Descargue los archivos de `2.0.0-rc.1` en la [página de la versión](https://github.com/spbmolot/MDHAPS-CMS/releases/tag/v2.0.0-rc.1). Compruebe las sumas de verificación antes de extraerlos.

| Archivo                        | Finalidad                                                                                      |
| ------------------------------ | ---------------------------------------------------------------------------------------------- |
| `mdhaps-2.0.0-rc.1.tar.gz`          | Código fuente para Linux con instaladores y ejemplos de configuración                          |
| `mdhaps-2.0.0-rc.1.zip`             | Los mismos archivos en formato ZIP para Windows                                                |
| `manifest.json`                | Revisión de Git, versiones de herramientas, rutas, tamaños, permisos y SHA-256 de cada archivo |
| `SHA256SUMS`                   | Sumas de comprobación de ambos archivos de código y del manifiesto                             |
| `mdhaps-2.0.0-rc.1-docs.zip`        | Manual sin conexión en diez idiomas                                                            |
| `mdhaps-2.0.0-rc.1-docs.zip.sha256` | Suma de comprobación del manual                                                                |

Usa los archivos con el nombre del proyecto. Los paquetes Source code generados por GitHub pueden diferir en contenido y sumas de comprobación. La instalación descarga dependencias por la red. Para leer el manual sin conexión, descomprime todo el archivo del manual y abre `index.html` en la carpeta resultante.

## Verifica una descarga

Descarga el paquete de tu plataforma y `SHA256SUMS` en la misma carpeta. Confirma el repositorio, la etiqueta y el origen de la suma antes de ejecutar el instalador. La suma detecta daños y por sí sola no acredita la identidad del editor. Ante cualquier discrepancia, detente y vuelve a descargar los archivos correspondientes de la misma versión.

En Linux ejecuta estos comandos en la carpeta de descarga. Para verificar juntos los tres archivos, descarga ambos paquetes y el manifiesto y ejecuta `sha256sum --check SHA256SUMS`.

```bash
grep -F '  mdhaps-2.0.0-rc.1.tar.gz' SHA256SUMS | sha256sum --check --strict &&
  tar -xzf mdhaps-2.0.0-rc.1.tar.gz
```

En Windows usa PowerShell. Elige una ruta de extracción sin usar.

```powershell
$archive = "mdhaps-2.0.0-rc.1.zip"
$expected = (Get-Content SHA256SUMS | Where-Object { $_.EndsWith("  $archive") })
if (@($expected).Count -ne 1) { throw "Missing or duplicate checksum" }
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $archive).Hash -ne $expected.Split(" ")[0]) {
    throw "SHA-256 mismatch"
}
Expand-Archive -LiteralPath $archive -DestinationPath .\mdhaps-download
```

Tras verificar, abre `mdhaps-2.0.0-rc.1` y sigue la [guía de instalación](installation.md). Conserva el manifiesto y el paquete para restaurar esta versión exacta del programa en caso de reversión.

## Compilaciones locales para responsables de mantenimiento

Usa un clon limpio de la rama de publicación. Comprueba las versiones en `.node-version` y `package.json`, activa un entorno Python 3.12 e instala dependencias. Si Linux solo ofrece `python3`, úsalo en lugar de `python`.

```sh
git status --short
pnpm install --frozen-lockfile
python -m pip install -r core/api/requirements-dev.txt
python tools/reference.py --check
python tools/credits/generate.py --check
pnpm docs:check
pnpm test:release
pnpm lint
pnpm type-check
pnpm test
pnpm build
```

Deben coincidir la versión del sitio en `package.json`, la del proyecto en `core/api/pyproject.toml` y `__version__` en `core/api/app/__init__.py`. Confirma los cambios en Git antes de empaquetar. El generador lee `HEAD` con los finales de línea originales de Git para crear paquetes de código reproducibles. Las ediciones locales, cambios preparados y archivos sin seguimiento quedan fuera de esos paquetes. El generador HTML lee el árbol de trabajo.

```sh
pnpm release:build
pnpm release:verify
pnpm docs:build
python tools/release/manual.py
```

El código queda en `dist/release` y el manual sin conexión en `dist/manual`. Para una compilación nueva usa carpetas de salida vacías. Puedes elegir otra para el código. El ejemplo también comprueba que la etiqueta solicitada coincida con el número de versión.

```sh
python tools/release/source.py build --tag v2.0.0-rc.1 --output dist/candidate
python tools/release/source.py verify --tag v2.0.0-rc.1 --output dist/candidate
```

El generador contrasta con Git rutas, tipos, modos y contenido de archivos en ambos paquetes. Rechaza enlaces, conflictos de mayúsculas y minúsculas, archivos locales de entorno y datos comunes de ejecución en carpetas de código. Revisa los cambios a mano antes de enviarlos. Un filtro de rutas no detecta secretos incrustados en el código. Revisa también [licencias y atribución](licensing.md).

## Comprobaciones y borradores en GitHub

Prueba la candidata en copias aisladas. La versión estable 2.0 requiere autorización de cada titular y 30 días de observación por proyecto. Comprueba las consultas y el CRM en un sitio de servicios, la aprobación y publicación en un medio, y la importación y búsqueda en un catálogo. Resuelve los fallos críticos, las pérdidas de datos y las discrepancias sin explicar antes de publicar. Aún no se ha fijado el periodo de soporte de 1.x.

1. La [CI](../../.github/workflows/ci.yml) prueba la actualización con SQLite y la [prueba de reversión](../../.github/workflows/profile.yml) la comprueba con PostgreSQL y acceso al sitio a través de nginx. Ambas pruebas parten del código de `v1.0.0`, actualizan el esquema de `026` a `032` y verifican que se puedan restaurar la versión anterior y sus datos. Para repetir la prueba de SQLite en local, ejecuta `python deploy/installers/recovery_drill.py --require-node-build` en un clon de Git que incluya la etiqueta de la versión.
2. Prueba una versión candidata ejecutando manualmente [Source distribution](../../.github/workflows/distribution.yml) en Actions. Linux y Windows generan y verifican ambos paquetes, extraen el formato nativo, comprueban los requisitos del instalador e instalan las dependencias desde el archivo de bloqueo.
3. Busca `mdhaps-source-Linux`, `mdhaps-source-Windows` y `mdhaps-offline-manual` en los resultados de CI. Los artefactos se conservan 14 días. Una ejecución manual termina sin crear una versión.
4. Solo cuando decidas publicar, envía una etiqueta nueva como `v2.0.0-rc.1` para el commit verificado. Protege las etiquetas `v*` con reglas del repositorio. Crear la etiqueta vuelve a ejecutar CI y la prueba de actualización y reversión. Si todo pasa, otra tarea con `contents: write` comprueba manifiestos, sumas y commit etiquetado. Adjunta los archivos de una compilación del código y de la compilación independiente del manual a un [borrador sin publicar](https://cli.github.com/manual/gh_release_create).
5. Abre el borrador, revisa los adjuntos y añade instrucciones de migración y reversión a las notas de versión. Si se interrumpió la carga, comprueba primero si hay un borrador parcial. Un responsable de mantenimiento publica la versión. [Publicar paquetes en npm](../../.github/workflows/release.yml) y [actualizar servidores](../../.github/workflows/deploy.yml) son operaciones separadas.

Ambas comprobaciones cubren el paso de `1.2.0` a `1.3.0` sin cambiar el esquema y las actualizaciones desde `1.3.0` y `1.3.1` a la versión actual. El siguiente comando prueba la última actualización y su reversión. Compara los registros, los archivos y las asociaciones de importación.

```sh
python deploy/installers/recovery_drill.py --from-ref v1.3.1 --require-node-build
```

## Previsión de compatibilidad en modo de solo lectura

Desde `core/api` de la versión candidata, defina `DATABASE_URL` para una copia de prueba, `CONFIG_DIR` y `THEMES_DIR`. Para los complementos activos, dirija `PLUGINS_DIR` a una copia de sus archivos. SQLite requiere una base desconectada sin datos pendientes en el diario ni en el WAL. PostgreSQL usa una sola transacción de lectura. Ambos comandos devuelven JSON sin consultar servicios externos.

```sh
python -B -m scripts.upgrade_preflight --target 2.0.0-rc.1
python -B -m scripts.upgrade_preflight --target 2.0.0
```

El primer comando comprueba los requisitos de 2.0.0-rc.1. El segundo hace una previsión para 2.0.0 a partir de los esquemas, bloques de página, temas, complementos, integraciones y colas conocidos. La versión de la API coincide por defecto con la de destino. Para indicar otras versiones, use `--target-api`, `--target-sdk` y `--target-plugin-api`. En la instalación de prueba 1.9.0, el tema activo Default acepta 1.9 y devuelve `theme_incompatible` para 2.0 debido al límite `<2.0.0`. Use una versión del tema ya probada. Cambiar el límite no demuestra la compatibilidad.

El código de salida 0 indica que no se conocen impedimentos, 1 un error de comprobación y 2 impedimentos o falta de datos. Resuelva los problemas de `blockers`, reúna pruebas para `unknowns` y revise `warnings` y `not_checked`. Documente por separado las excepciones aprobadas con su motivo, responsable y fecha de revisión. No anulan los fallos. Repita la comprobación tras las correcciones.

## Ensayo de actualización y reversión

En la raíz de un clon de confianza con la etiqueta `v1.3.1`, prepare Python 3.12 con las dependencias de la API, Docker para Redis y las herramientas de PostgreSQL en `PATH` (`initdb`, `pg_ctl`, `createdb`, `psql`, `pg_dump`, `pg_restore`). En Linux use una cuenta sin privilegios. El ejemplo usa una copia guardada del código fuente 1.9.1 en `../mdhaps-1.9.1` sin presuponer que exista una etiqueta publicada. Elija un nombre nuevo para el informe.

```sh
python tests/compatibility/upgrade_path.py --latest-1x ../mdhaps-1.9.1 --candidate . --direct --require-2 --engine both --redis-docker --report upgrade-matrix.json
```

Pruebe tres rutas en SQLite y PostgreSQL, incluida la restauración de la copia de seguridad. Pase de 1.3.1 a 2.0.0-rc.1 directamente o mediante la copia guardada de 1.9.1. La tercera ruta empieza en 1.9.1. Repita `--via` en orden ascendente para otras versiones intermedias anteriores a la última 1.x.

Cada paso verifica la revisión de la base, el contenido, la traducción, los bloques, el archivo multimedia, el formulario y las solicitudes. También prueba una nueva publicación y una nueva solicitud. Para la [reversión](recovery.md), se restaura la copia inicial en otra base vacía con el código anterior. Los datos guardados deben permanecer y los registros de prueba posteriores deben desaparecer. En producción, pause antes las escrituras o acuerde cómo trasladar los cambios posteriores a la copia.

Compare `preflight_before` y `preflight_after`. Los bloqueos o las dudas pendientes impiden superar la prueba. Con `--require-2`, `two_ready` confirma los seis escenarios. GitHub exige una etiqueta publicada de la última 1.x a partir de 1.9.1. Una copia local basta para el ensayo. Para esta versión candidata, GitHub comprueba el código fuente de la etiqueta `v1.9.1`. El borrador de la versión candidata utiliza `--draft --prerelease`.

**Resultados de la versión 1.9.0.** En Windows se superaron las seis pruebas de actualización y reversión con SQLite 3.49.1 y PostgreSQL 17.6. En 1.3.1, `schema_upgrade_required` señalaba la revisión 028. Tras migrar a 031, las seis comprobaciones devolvieron `no_blockers_found`. La restauración conservó todos los registros y solicitudes verificados de las copias.

## Instalación limpia y reinicio

Las [pruebas de carga y actualización](../../.github/workflows/scale.yml) y las [pruebas de instalación](../../.github/workflows/installation-rehearsal.yml) se ejecutan antes de crear el borrador de la versión. Las segundas cubren directorios vacíos, reinicio de procesos, actualización, restauración y Studio en Linux y Windows. En local se necesitan las dependencias del flujo de trabajo, incluido Chromium. En las máquinas Windows alojadas, `--tcp-fixture` activa un emulador de Redis.

La opción `--clean` instala los dos temas en directorios separados, abre Studio en diez idiomas y reinicia los procesos de la aplicación. En Linux con Redis instalado, añade `--redis-server` para prescindir de Docker.

```sh
python tests/compatibility/installation.py --clean --output clean-install.json
```

```sh
pnpm exec playwright install chromium
python tests/compatibility/installation.py --output installation-report.json
```

Compruebe por separado un reinicio real en equipos de prueba limpios con Windows y Linux. La herramienta crea publicaciones, formularios y solicitudes. Instale 1.3.1 y ejecute los comandos desde una copia independiente de la candidata en el mismo equipo. Sustituya `https://cms.test` por un origen HTTPS cuyo nombre resuelva a la IP local del equipo. Use `--ca` para una autoridad de certificación de prueba. Conserve el mismo archivo de seguimiento fuera de la instalación. Para Studio, repita todos los pasos en otro sitio con un archivo de seguimiento diferente, la importación de `examples/studio` y `--theme studio`.

Defina temporalmente las variables de entorno `MDHAPS_ADMIN_EMAIL` y `MDHAPS_ADMIN_PASSWORD`. Compruebe el inicio de sesión, la publicación y la recepción de una solicitud.

En cada servidor de prueba con una instalación limpia de Windows o Linux, ejecuta `installed` y `rebooted` con la versión `2.0.0-rc.1`. Para Studio añade `--theme studio` a ambos comandos. Entre ambos pasos reinicia únicamente el servidor de prueba. Evita iniciar servicios manualmente antes de la segunda comprobación. La prueba compara los identificadores del equipo y del arranque, verifica el inicio automático de la API, el panel, el tema y el servicio de plugins, y comprueba que se conserven publicaciones y solicitudes. Usa un archivo independiente por servidor.

El ejemplo muestra el ciclo completo desde una versión anterior. Para comprobar la candidata, cambia la versión en los dos primeros comandos y termina tras la prueba de reinicio.

```sh
python tests/compatibility/installation_probe.py installed --origin https://cms.test --version 1.3.1 --receipt ../machine.json --disposable-site
```

Reinicie el sistema operativo a mano, vuelva a definir las variables y espere a que arranquen los servicios. La herramienta comprueba que se ha reiniciado el mismo equipo.

```sh
python tests/compatibility/installation_probe.py rebooted --origin https://cms.test --version 1.3.1 --receipt ../machine.json --disposable-site
```

Cree y verifique una copia de seguridad, actualice el sitio a 2.0.0-rc.1 y compruebe los datos antiguos y nuevos.

```sh
python tests/compatibility/installation_probe.py upgraded --origin https://cms.test --version 2.0.0-rc.1 --receipt ../machine.json --disposable-site
```

Restaure el código de 1.3.1 y los datos guardados, conservando el archivo de seguimiento.

```sh
python tests/compatibility/installation_probe.py restored --origin https://cms.test --version 1.3.1 --receipt ../machine.json --disposable-site
```

Compruebe las publicaciones y solicitudes originales. Los datos exclusivos de la candidata deben haber desaparecido. Guarde los resultados de cada sistema y tema. El reinicio automático de procesos no demuestra que se haya reiniciado el equipo.

El resumen de los registros de una misma versión omite direcciones e identificadores de equipos y registros. Indica un archivo distinto por sistema para la candidata. El código 0 requiere los dos sistemas y dos arranques diferentes de cada equipo. Verifica la autenticidad de los archivos por separado.

```sh
python tests/compatibility/reboot_report.py --version 2.0.0-rc.1 ../windows-rc.json ../linux-rc.json
```

## Registro de los tres pilotos

Guarde el archivo fuera del repositorio. Asigne códigos anónimos distintos al sitio de servicios, la publicación y el catálogo. Incluya referencias de permisos y controles, RTO y RPO acordados en segundos, fecha inicial UTC y 30 días consecutivos con sus informes. Anote a diario errores críticos abiertos, pérdidas de datos confirmados y omisiones sin explicar. Introduzca cero solo después de verificar.

Copia los registros anteriores en la plantilla nueva. Indica las mediciones en `actual_rto_seconds` y `actual_rpo_seconds`, que deben cumplir los límites acordados. Documenta las cuatro pruebas de la plantilla de cada proyecto.

```bash
python tests/compatibility/pilot_readiness.py --template ../pilots.json
python tests/compatibility/pilot_readiness.py --check ../pilots.json
```

Se exige un envío o publicación verificado, ausencia de pérdidas y omisiones durante el periodo y ningún error crítico abierto al final. La plantilla vacía no pasa. El equipo verifica los permisos y las pruebas y decide sobre el lanzamiento.

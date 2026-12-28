# Publicación del código fuente y del manual

## Qué descargar

Descarga todos los archivos de una misma versión en la [página de versiones de MDHAPS](https://github.com/spbmolot/MDHAPS-CMS/releases). Los nombres de archivo siguientes corresponden a la versión `1.3.1`.

| Archivo                        | Finalidad                                                                                      |
| ------------------------------ | ---------------------------------------------------------------------------------------------- |
| `mdhaps-1.3.1.tar.gz`          | Código fuente para Linux con instaladores y ejemplos de configuración                          |
| `mdhaps-1.3.1.zip`             | Los mismos archivos en formato ZIP para Windows                                                |
| `manifest.json`                | Revisión de Git, versiones de herramientas, rutas, tamaños, permisos y SHA-256 de cada archivo |
| `SHA256SUMS`                   | Sumas de comprobación de ambos archivos de código y del manifiesto                             |
| `mdhaps-1.3.1-docs.zip`        | Manual sin conexión en diez idiomas                                                            |
| `mdhaps-1.3.1-docs.zip.sha256` | Suma de comprobación del manual                                                                |

Usa los archivos con el nombre del proyecto. Los paquetes Source code generados por GitHub pueden diferir en contenido y sumas de comprobación. La instalación descarga dependencias por la red. Para leer el manual sin conexión, descomprime todo el archivo del manual y abre `index.html` en la carpeta resultante.

## Verifica una descarga

Descarga el paquete de tu plataforma y `SHA256SUMS` en la misma carpeta. Confirma el repositorio, la etiqueta y el origen de la suma antes de ejecutar el instalador. La suma detecta daños y por sí sola no acredita la identidad del editor. Ante cualquier discrepancia, detente y vuelve a descargar los archivos correspondientes de la misma versión.

En Linux ejecuta estos comandos en la carpeta de descarga. Para verificar juntos los tres archivos, descarga ambos paquetes y el manifiesto y ejecuta `sha256sum --check SHA256SUMS`.

```bash
grep -F '  mdhaps-1.3.1.tar.gz' SHA256SUMS | sha256sum --check --strict &&
  tar -xzf mdhaps-1.3.1.tar.gz
```

En Windows usa PowerShell. Elige una ruta de extracción sin usar.

```powershell
$archive = "mdhaps-1.3.1.zip"
$expected = (Get-Content SHA256SUMS | Where-Object { $_.EndsWith("  $archive") })
if (@($expected).Count -ne 1) { throw "Missing or duplicate checksum" }
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $archive).Hash -ne $expected.Split(" ")[0]) {
    throw "SHA-256 mismatch"
}
Expand-Archive -LiteralPath $archive -DestinationPath .\mdhaps-download
```

Tras verificar, abre `mdhaps-1.3.1` y sigue la [guía de instalación](installation.md). Conserva el manifiesto y el paquete para restaurar esta versión exacta del programa en caso de reversión.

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
python tools/release/source.py build --tag v1.3.1 --output dist/candidate
python tools/release/source.py verify --tag v1.3.1 --output dist/candidate
```

El generador contrasta con Git rutas, tipos, modos y contenido de archivos en ambos paquetes. Rechaza enlaces, conflictos de mayúsculas y minúsculas, archivos locales de entorno y datos comunes de ejecución en carpetas de código. Revisa los cambios a mano antes de enviarlos. Un filtro de rutas no detecta secretos incrustados en el código. Revisa también [licencias y atribución](licensing.md).

## Comprobaciones y borradores en GitHub

1. La [CI](../../.github/workflows/ci.yml) prueba la actualización con SQLite y la [prueba de reversión](../../.github/workflows/profile.yml) la comprueba con PostgreSQL y acceso al sitio a través de nginx. Ambas pruebas parten del código de `v1.0.0`, actualizan el esquema de `026` a `028` y verifican que se puedan restaurar la versión anterior y sus datos. Para repetir la prueba de SQLite en local, ejecuta `python deploy/installers/recovery_drill.py --require-node-build` en un clon de Git que incluya la etiqueta de la versión.
2. Prueba una versión candidata ejecutando manualmente [Source distribution](../../.github/workflows/distribution.yml) en Actions. Linux y Windows generan y verifican ambos paquetes, extraen el formato nativo, comprueban los requisitos del instalador e instalan las dependencias desde el archivo de bloqueo.
3. Busca `mdhaps-source-Linux`, `mdhaps-source-Windows` y `mdhaps-offline-manual` en los resultados de CI. Los artefactos se conservan 14 días. Una ejecución manual termina sin crear una versión.
4. Solo cuando decidas publicar, envía una etiqueta nueva como `v1.3.1` para el commit verificado. Protege las etiquetas `v*` con reglas del repositorio. Crear la etiqueta vuelve a ejecutar CI y la prueba de actualización y reversión. Si todo pasa, otra tarea con `contents: write` comprueba manifiestos, sumas y commit etiquetado. Adjunta los archivos de una compilación del código y de la compilación independiente del manual a un [borrador sin publicar](https://cli.github.com/manual/gh_release_create).
5. Abre el borrador, revisa los adjuntos y añade instrucciones de migración y reversión a las notas de versión. Si se interrumpió la carga, comprueba primero si hay un borrador parcial. Un responsable de mantenimiento publica la versión. [Publicar paquetes en npm](../../.github/workflows/release.yml) y [actualizar servidores](../../.github/workflows/deploy.yml) son operaciones separadas.

Ambas pruebas cubren además `1.2.0` → `1.3.0` y la actualización desde `1.3.0` al código actual sin cambiar el esquema. Ejecute el siguiente comando para ensayar esta última actualización y su reversión en local. Compare contenidos, archivos y correspondencias con los registros de origen.

```sh
python deploy/installers/recovery_drill.py --from-ref v1.3.0 --require-node-build
```

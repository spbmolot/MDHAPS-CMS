# Copias de seguridad, restauración y reversión

La copia de seguridad del sitio contiene la base de datos, las cargas con variantes WebP, la configuración, los plugins locales con `approved.json` y una copia de `core/api/.env` llamada `api.env` si existe. Mantenla en privado. Guarda aparte la versión del código o el commit exacto de Git, los ajustes de servicio, los certificados y los secretos externos al archivo. Planifica por separado la recuperación de Redis, ClickHouse y el almacenamiento externo. El índice de búsqueda se reconstruye desde el contenido.

## Crea y verifica una copia

Ejecuta como operador de copias. Los comandos usan las ubicaciones predeterminadas de los instaladores de servicios. En desarrollo ejecuta desde `core/api` con el intérprete de `.venv` de la raíz. Para una instantánea de migración coherente, pausa las escrituras, incluidas las de la API, tareas en segundo plano y servidor de plugins. Una copia programada en vivo puede captar archivos y filas de la base de datos en momentos ligeramente distintos.

Sustituye la ruta de ejemplo por el nombre exacto del registro de creación. `verify` lee el archivo sin sustituir datos del sitio. `--match-release` requiere que coincidan los archivos de la API y las migraciones. Si hace falta, usa `--expected-revision` con la revisión registrada para esta copia concreta.

```bash
cd /var/www/mdhaps/core/api
sudo venv/bin/python scripts/backup.py create --label manual --keep 14
sudo venv/bin/python scripts/backup.py list
ARCHIVE=/var/www/mdhaps/backups/mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz
sudo venv/bin/python scripts/backup.py verify "$ARCHIVE" --match-release
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
$py = '.\venv\Scripts\python.exe'
& $py scripts\backup.py create --label manual --keep 14
if ($LASTEXITCODE) { throw 'Backup failed' }
& $py scripts\backup.py list
$archive = 'C:\Sites\mdhaps\backups\mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz'
& $py scripts\backup.py verify $archive --match-release
if ($LASTEXITCODE) { throw 'Verification failed' }
```

- `--keep` se aplica por separado a cada etiqueta. La tarea nocturna conserva 14 copias sin etiqueta. Las actualizaciones conservan 10 copias `before-update`. `--keep 0` desactiva la limpieza para ese comando. Vigila el espacio ocupado por las copias `pre-restore` y las instantáneas de versiones.
- Comprueba `mdhaps-backup.timer` en Linux y la tarea programada `MDHAPS backup` en Windows. Revisa la última ejecución y el espacio libre. Programar una copia no garantiza que se haya completado correctamente.
- Para una ubicación personalizada de plugins, especifica `--plugins-dir` antes del subcomando y úsalo siempre en la programación, creación y recuperación. El formato antiguo 1 deja intactos los archivos de plugins locales. Guarda una copia de ellos aparte.

## Almacenamiento externo

1. Monta un destino independiente para este sitio. Confirma que el servicio de copias puede acceder al volumen previsto. Solo entonces crea el marcador vacío `.mdhaps-offsite` en la carpeta montada. El marcador ayuda a detectar la falta del montaje.
2. Prepara un directorio privado de claves fuera de la instalación, las carpetas de datos y ambas ubicaciones de copias. Ejecuta `keygen` una vez. Guarda una copia protegida independiente de la clave y conserva las antiguas mientras necesites sus archivos.
3. Añade ambas rutas absolutas a `core/api/.env`. En Windows elige una ruta accesible a la tarea programada, incluso una UNC si hace falta. Si ambos valores están vacíos, las copias se quedan en local. Si falta la clave o el marcador o la configuración está incompleta, la copia falla.

```bash
cd /var/www/mdhaps/core/api
sudo touch /mnt/remote/mdhaps-site/.mdhaps-offsite
sudo venv/bin/python scripts/backup.py keygen /etc/mdhaps/keys/site.key
```

```dotenv
MDHAPS_OFFSITE_DIR=/mnt/remote/mdhaps-site
MDHAPS_BACKUP_KEY_FILE=/etc/mdhaps/keys/site.key
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
New-Item -ItemType File -Path 'X:\mdhaps-site\.mdhaps-offsite'
.\venv\Scripts\python.exe scripts\backup.py keygen C:\Ops\keys\site.key
```

```dotenv
MDHAPS_OFFSITE_DIR=X:/mdhaps-site
MDHAPS_BACKUP_KEY_FILE=C:/Ops/keys/site.key
```

Repite la creación. Confirma el archivo cifrado `.tar.gz.enc` en el almacenamiento externo y revisa `config/.last-offsite-backup.json`. El archivo local `.tar.gz` sigue siendo confidencial. Prueba la restauración desde la copia externa con la clave guardada aparte. Un punto de montaje local por sí solo no confirma que haya una copia en otra máquina.

## Restaura en un destino independiente

1. Usa código de confianza que corresponda al archivo, un entorno Python preparado, carpetas de datos vacías y el mismo motor de base de datos. Conserva intactos el sitio y la base originales. En PostgreSQL prepara una base aparte vacía con `pg_dump`, `pg_restore` y `psql` disponibles. No ejecutes `init_db.py` antes de restaurar. Reserva espacio temporal para el archivo extraído y copias de las carpetas de datos.
2. Mantén el destino de recuperación desconectado. Detén la API y el servidor de plugins, desactiva las escrituras programadas, las notificaciones salientes y las integraciones. Configura instancias distintas de Redis y búsqueda para la prueba. Nunca conectes la instalación de prueba a una base de producción.
3. Verifica la copia en el destino. Si está cifrada, pasa la clave correspondiente mediante `MDHAPS_BACKUP_KEY_FILE`. Si necesitas la configuración archivada, usa `verify --extract-env` con un archivo privado nuevo fuera del sitio. Revisa y adapta credenciales, rutas y URL antes de escribir `core/api/.env` en el destino. La restauración conserva este archivo.
4. Los comandos siguientes reemplazan la base y las carpetas de datos administradas del destino. Verifica primero las rutas y la copia. Mantén activa la copia automática de seguridad. Si el esquema PostgreSQL difiere de la revisión archivada, restaura en una base vacía. Si la copia es de otra versión, prepara primero el código correspondiente.

```bash
cd /srv/recovered/core/api
ARCHIVE=/mnt/remote/mdhaps-site/mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz.enc
export MDHAPS_BACKUP_KEY_FILE=/etc/mdhaps/keys/site.key
venv/bin/python scripts/backup.py verify "$ARCHIVE" --match-release && \
  venv/bin/python scripts/backup.py restore "$ARCHIVE" --match-release --yes
```

```powershell
Set-Location C:\Recovered\core\api
$py = '.\venv\Scripts\python.exe'
$archive = 'X:\mdhaps-site\mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz.enc'
$env:MDHAPS_BACKUP_KEY_FILE = 'C:\Ops\keys\site.key'
& $py scripts\backup.py verify $archive --match-release
if ($LASTEXITCODE) { throw 'Verification failed' }
& $py scripts\backup.py restore $archive --match-release --yes
if ($LASTEXITCODE) { throw 'Restore failed' }
```

## Revierte una actualización fallida

Mantén el tráfico en pausa. Detén todos los procesos de escritura y espera a que terminen las copias de seguridad. En el servidor afectado usa la copia `before-update` verificada y la instantánea anterior del código indicadas en el registro de actualización. Los ejemplos presuponen una instalación desde código local, una copia elegida y revisada expresamente, ajustes correctos de destino y otra copia verificada. En PostgreSQL elige una base vacía aparte antes de restaurar entre versiones de esquema. Como el código actual puede diferir del anterior, verifica por separado con el código correspondiente antes de operar sobre la instalación.

```bash
set -e
cd /var/www/mdhaps/core/api
sudo systemctl stop mdhaps-admin mdhaps-theme mdhaps-api mdhaps-plugins
name=mdhaps-YYYYMMDD-HHMMSS-fff-before-update
archive="/var/www/mdhaps/backups/$name.tar.gz"
source_dir="/var/www/mdhaps/backups/source-$name"
sudo test -f "$source_dir/package.json"
sudo venv/bin/python scripts/backup.py verify "$archive"
sudo venv/bin/python scripts/backup.py restore "$archive" --yes
sudo MDHAPS_SOURCE_DIR="$source_dir" bash /var/www/mdhaps/deploy/installers/update.sh --no-backup
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
Stop-Service -Name mdhaps-admin,mdhaps-theme,mdhaps-api,mdhaps-plugins -ErrorAction Stop
$name = 'mdhaps-YYYYMMDD-HHMMSS-fff-before-update'
$archive = "C:\Sites\mdhaps\backups\$name.tar.gz"
$env:MDHAPS_SOURCE_DIR = "C:\Sites\mdhaps\backups\source-$name"
if (!(Test-Path "$env:MDHAPS_SOURCE_DIR\package.json")) { throw 'Release missing' }
$py = '.\venv\Scripts\python.exe'
& $py scripts\backup.py verify $archive
if ($LASTEXITCODE) { throw 'Verification failed' }
& $py scripts\backup.py restore $archive --yes
if ($LASTEXITCODE) { throw 'Restore failed' }
& 'C:\Sites\mdhaps\deploy\installers\update.ps1' -NoBackup
```

Una instalación Git usa un commit anterior en lugar de una carpeta de versión. En ese caso omite las comprobaciones anteriores de la carpeta de código. Tras restaurar los datos correspondientes, elimina la variable `MDHAPS_SOURCE_DIR` y ejecuta el actualizador instalado con `--ref COMMIT --no-backup` o `-Ref COMMIT -NoBackup`. Sustituye `COMMIT` por el identificador anotado. Estas opciones omiten la copia del actualizador. Úsalas solo con una copia de recuperación verificada.

## Confirma la recuperación

Verifica el acceso de los servicios a las carpetas de datos y protege los secretos de configuración. Comprueba la [disponibilidad del servidor](production.md), el acceso de administrador, las publicaciones traducidas, las URL multimedia, las aprobaciones de plugins, la búsqueda y la próxima copia. Si la búsqueda está activa y el actualizador no reconstruyó el índice, ejecuta `python scripts/reindex_search.py` desde `core/api` con el entorno de destino. Compara los datos con la última publicación conocida. Anota la hora de la instantánea y la duración de la restauración antes de reanudar el tráfico.

## Verificación de originales

Al crear, verificar y restaurar el archivo, el sistema compara los originales con los registros multimedia de la instantánea de SQLite o PostgreSQL. Comprueba la presencia, el tamaño y la suma `SHA-256` si está registrada. Una discrepancia detiene la copia nueva antes de la rotación. Pausa las escrituras, repite la copia y prueba la restauración por separado.

Para la primera restauración de SQLite, la carpeta predeterminada de complementos puede contener `plugins/README.md` sin modificar y archivos `.gitkeep` vacíos. Si hay otros datos, consérvalos y elige carpetas de destino vacías.

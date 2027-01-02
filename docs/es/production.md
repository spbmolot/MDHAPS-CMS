# Instalación, actualización y supervisión del servidor

**`2.0.0-rc.1` es una versión candidata. Usa solo una copia de prueba aislada. Conserva el código anterior, haz una copia de seguridad de los datos y prueba la reversión antes de actualizar.**

Usa los instaladores de servicios en un servidor aislado donde MDHAPS pueda controlar el sitio, los nombres de servicios, los puertos elegidos y la configuración del proxy. En una estación de trabajo usa el [instalador local](installation.md). Antes de cambiar una instalación existente, programa una ventana de mantenimiento y prepara una [copia de seguridad probada](recovery.md).

## Antes de comenzar

1. Prepara Ubuntu o Debian con `apt-get` y `systemd` o Windows Server con acceso de administrador. Elige un sistema con Python `3.12` disponible. La compilación requiere Node.js `>=24.24.0 <25` y pnpm `8.15.0`. Los instaladores pueden instalar paquetes del sistema. Revísalos antes de ejecutarlos como administrador.
2. Apunta el dominio a este host. Permite tráfico en los puertos `80` y `443` y revisa los registros IPv4 e IPv6. Reserva los puertos internos para procesos locales. Si un proxy o balanceador ya termina TLS, adapta el origen y el reenvío antes de admitir tráfico.
3. Prepara un Redis dedicado para sesiones de navegador. Linux instala Redis localmente. Windows usa por defecto un servidor existente en `127.0.0.1:6379` o `MDHAPS_REDIS_URL`. La opción `MDHAPS_REDIS=1` selecciona Memurai Developer solo para desarrollo o pruebas, según las [preguntas frecuentes del proveedor](https://www.memurai.com/faq).
4. Elige SQLite para un sitio pequeño o prepara una base de datos PostgreSQL vacía, su propietario y herramientas cliente compatibles. Ningún instalador de servidor crea la base PostgreSQL. Prevé espacio para dependencias, compilación, cargas, restauraciones temporales y copias de seguridad.
5. Verifica la suma de comprobación de la versión y descomprime el código en una carpeta distinta del destino. Conserva esa versión. Para repositorios privados, usa una copia de trabajo de confianza y pasa su ruta en `MDHAPS_SOURCE_DIR`. Nunca incluyas tokens de acceso en la URL del repositorio.

## Linux con nginx y systemd

Ejecuta desde el directorio del código fuente. El instalador interactivo solicita destino, dominio, puertos, servicios, base de datos y credenciales de administrador. El destino predeterminado es `/var/www/mdhaps`.

```bash
sudo MDHAPS_SOURCE_DIR="$PWD" bash deploy/installers/install.sh
```

Para la instalación desatendida inyecta `MDHAPS_ADMIN_PASSWORD` desde una variable protegida de la tarea. Sustituye el dominio y la dirección del ejemplo. El comando siguiente solicita un certificado de Let's Encrypt mediante Certbot, activa la búsqueda y deja ClickHouse desactivado. Usa un solo método de instalación por sitio.

```bash
sudo --preserve-env=MDHAPS_ADMIN_PASSWORD \
  MDHAPS_NONINTERACTIVE=1 MDHAPS_SOURCE_DIR="$PWD" \
  MDHAPS_INSTALL_DIR=/var/www/mdhaps MDHAPS_DOMAIN=cms.example.org \
  MDHAPS_ADMIN_EMAIL=admin@example.org MDHAPS_DB=sqlite \
  MDHAPS_HTTPS=1 MDHAPS_LE_EMAIL=admin@example.org \
  MDHAPS_SEARCH=1 MDHAPS_ANALYTICS=0 bash deploy/installers/install.sh
```

Ejecuta estas comprobaciones en el host. Si falta `systemd`, puede que el script haya escrito archivos sin iniciar servicios. Considera la instalación incompleta en ese caso.

```bash
sudo nginx -t
sudo systemctl status mdhaps-api mdhaps-admin mdhaps-theme mdhaps-plugins --no-pager
sudo systemctl list-timers mdhaps-backup.timer
sudo journalctl -u mdhaps-api -u mdhaps-admin -u mdhaps-theme -n 60 --no-pager
```

## Windows Server con IIS y NSSM

Abre Windows PowerShell como administrador en la carpeta del código fuente. El instalador usa Chocolatey, IIS URL Rewrite y ARR, NSSM y opcionalmente win-acme. Prepara primero la conexión a Redis. El destino predeterminado es `C:\Sites\mdhaps`.

```powershell
$env:MDHAPS_SOURCE_DIR = (Get-Location).Path
.\deploy\installers\install.ps1
```

Para la instalación desatendida inyecta `MDHAPS_ADMIN_PASSWORD` y `MDHAPS_REDIS_URL` en un proceso aislado de aprovisionamiento. Sustituye los valores de ejemplo antes de empezar. Este perfil usa un Redis existente. El instalador de Windows no instala ClickHouse.

```powershell
$env:MDHAPS_NONINTERACTIVE = '1'
$env:MDHAPS_SOURCE_DIR = (Get-Location).Path
$env:MDHAPS_INSTALL_DIR = 'C:\Sites\mdhaps'
$env:MDHAPS_DOMAIN = 'cms.example.org'
$env:MDHAPS_ADMIN_EMAIL = 'admin@example.org'
$env:MDHAPS_DB = 'sqlite'
$env:MDHAPS_HTTPS = '1'
$env:MDHAPS_LE_EMAIL = 'admin@example.org'
$env:MDHAPS_REDIS = '0'
$env:MDHAPS_SEARCH = '1'
.\deploy\installers\install.ps1
```

Revisa el estado de los servicios, la tarea de copia de seguridad y los registros del instalador.

```powershell
Get-Service -Name mdhaps-api,mdhaps-admin,mdhaps-theme,mdhaps-plugins
Get-ScheduledTaskInfo -TaskName 'MDHAPS backup'
Get-Content -LiteralPath 'C:\Sites\mdhaps\logs\install.log' -Tail 60
```

## Parámetros del instalador

| Variable                                                                           | Significado                                                                                                                                           |
| ---------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| `MDHAPS_SITE_NAME`, `MDHAPS_DOMAIN`                                                | Nombre del sitio y nombre del host sin esquema ni ruta.                                                                                               |
| `MDHAPS_THEME` | Para un sitio nuevo con Studio, define `MDHAPS_THEME=studio`. El valor inicial es `default`. Los ejemplos requieren una base de datos y un directorio de configuración vacíos. Las actualizaciones mantienen el tema. El instalador comprueba el tema activo de la API y contrasta la versión, los idiomas y los bloques en ejecución con el manifiesto. |
| `MDHAPS_PORT_API`, `MDHAPS_PORT_ADMIN`, `MDHAPS_PORT_THEME`, `MDHAPS_PORT_PLUGINS` | Puertos internos. Valores iniciales `8020`, `3011`, `3010`, `8030`. Usa puertos libres distintos.                                                     |
| `MDHAPS_DB`                                                                        | `sqlite` o `postgresql`. Para PostgreSQL define también `MDHAPS_DB_HOST`, `MDHAPS_DB_PORT`, `MDHAPS_DB_NAME`, `MDHAPS_DB_USER`, `MDHAPS_DB_PASSWORD`. |
| `MDHAPS_SEARCH`, `MDHAPS_PORT_SEARCH`                                              | `1` para instalar Meilisearch local, `0` para omitirlo.                                                                                               |
| `MDHAPS_ANALYTICS`, `MDHAPS_PORT_ANALYTICS`                                        | Solo Linux. `1` para instalar ClickHouse, `0` para omitirlo.                                                                                          |
| `MDHAPS_HTTPS`, `MDHAPS_LE_EMAIL`                                                  | Usa `1` y una dirección de contacto para emitir certificados automáticamente.                                                                         |
| `MDHAPS_OFFSITE_DIR`, `MDHAPS_BACKUP_KEY_FILE`                                     | Directorio externo de copias y archivo separado de clave privada. Consulta [Recuperación](recovery.md).                                               |

En Linux pasa variables adicionales mediante el entorno de aprovisionamiento o añade sus nombres a `sudo --preserve-env`. Pasa secretos solo desde un paso protegido. Revisa el archivo `core/api/.env` generado y los permisos sin imprimir secretos en CI. Conserva una copia de los ajustes proporcionados solo por el entorno del servicio.

En un servidor nuevo, `MDHAPS_SEARCH=0` omite la instalación local de Meilisearch y escribe `SEARCH_ENABLED=false` en `core/api/.env`. Una instalación local nueva también desactiva la búsqueda. Si falta este ajuste, la búsqueda sigue activa. Para un proveedor externo, define `SEARCH_ENABLED=true` y configura la [búsqueda](search.md). Reinicia la API y ejecuta `python scripts/reindex_search.py` desde `core/api`.

Al iniciar en local, `node start.js` lee el tema activo. Para Studio establece `THEME_RUNTIME_URL=http://127.0.0.1:3012/api/theme-runtime` y deja vacío `THEME_REVALIDATE_URL`. Default usa `/api/revalidate` en el puerto `3010`. Usa `THEME_PORT` para cambiar el puerto. Reinicia las aplicaciones al cambiar de tema.

## Disponibilidad y supervisión

Sustituye el origen de ejemplo en estos comandos. Ejecuta la prueba pública también desde fuera de la red del sitio. Verifica el certificado TLS y la redirección desde HTTP antes de iniciar sesión. En producción, el acceso al panel requiere HTTPS y el origen exacto en `ADMIN_ORIGINS`.

```bash
cd /var/www/mdhaps
curl -fsS https://cms.example.org/api/health/ready
curl -fsS https://cms.example.org/api/health/editorial
core/api/venv/bin/python deploy/operations/monitor.py public --url https://cms.example.org
```

```powershell
Set-Location C:\Sites\mdhaps
Invoke-RestMethod https://cms.example.org/api/health/ready
Invoke-RestMethod https://cms.example.org/api/health/editorial
.\core\api\venv\Scripts\python.exe deploy\operations\monitor.py public --url https://cms.example.org
```

- Comprueba `/api/health/live` para el proceso de API, `/api/health/ready` para disponibilidad pública y `/api/health/editorial` para la base de datos y el almacén de sesiones. Una interrupción de Redis puede bloquear a los editores mientras los lectores siguen viendo páginas.
- Inicia sesión en `/admin/login`, verifica una carga y una página traducida. Comprueba el índice de búsqueda si está activo. Confirma que una página inexistente devuelva HTTP 404. Aprueba y sincroniza solo [plugins](plugins.md) revisados.
- Usa `/api/health/operations` para colas y estado de la base de datos. Concede a la clave de supervisión solo `operations:read`. Guarda la configuración fuera del sitio y limita el acceso a la cuenta de supervisión. Ejecuta `test-alert` para comprobar la entrega y programa `check` periódicamente. El modo `accept` crea y borra contenido público de prueba. Úsalo en preproducción aislada. La búsqueda se comprueba solo si está activa.

Ejemplo de archivo de supervisión para Linux. En Windows sustituye las rutas absolutas por rutas locales como `C:/Sites/mdhaps`. Configura primero el marcador de copia externa. Reemplaza todos los valores de ejemplo y usa un receptor real de alertas.

```json
{
  "MDHAPS_MONITOR_URL": "https://cms.example.org",
  "MDHAPS_MONITOR_OWNER": "ops-on-call",
  "MDHAPS_MONITOR_ALERT_URL": "https://alerts.example.org/replace-me",
  "MDHAPS_MONITOR_API_KEY": "replace-me",
  "MDHAPS_MONITOR_DISK": "/var/www/mdhaps",
  "MDHAPS_MONITOR_BACKUP_MARKER": "/var/www/mdhaps/config/.last-offsite-backup.json",
  "MDHAPS_MONITOR_STATE": "/var/lib/mdhaps-monitor/incidents.json"
}
```

```bash
core/api/venv/bin/python deploy/operations/monitor.py test-alert --config /etc/mdhaps/monitor.json --config-only
core/api/venv/bin/python deploy/operations/monitor.py check --config /etc/mdhaps/monitor.json --config-only
```

```powershell
.\core\api\venv\Scripts\python.exe deploy\operations\monitor.py test-alert --config C:\Ops\monitor.json --config-only
.\core\api\venv\Scripts\python.exe deploy\operations\monitor.py check --config C:\Ops\monitor.json --config-only
```

## Actualiza un servidor en ejecución

1. Comprueba el espacio libre, las versiones de herramientas y el último archivo recuperable. Anota el commit actual o la carpeta de la versión. Pausa las escrituras y espera a que terminen las copias. Prueba primero en una réplica de preproducción. Mide la duración de la migración `032` en una copia del sitio. Pausa las escrituras durante la actualización y reserva espacio en disco para la copia de seguridad y el índice de etiquetas.
2. Extrae la versión nueva en otra carpeta y ejecuta el actualizador desde el sitio instalado. Define `MDHAPS_SOURCE_DIR` con la carpeta del nuevo código. Por defecto se crea una copia `before-update`. Los scripts pueden detener servicios, migrar la base de datos, recompilar aplicaciones y actualizar el índice de búsqueda.
3. Repite las pruebas de disponibilidad y un inicio de sesión real. Confirma que se reanudaron las copias programadas y la supervisión. Si falla la actualización, mantén el tráfico en pausa y sigue [Recuperación](recovery.md).

```bash
sudo MDHAPS_SOURCE_DIR=/srv/releases/mdhaps-2.0.0-rc.1 bash /var/www/mdhaps/deploy/installers/update.sh
```

```powershell
$env:MDHAPS_SOURCE_DIR = 'C:\Releases\mdhaps-2.0.0-rc.1'
& 'C:\Sites\mdhaps\deploy\installers\update.ps1'
```

Si la instalación sigue Git directamente, elimina la variable `MDHAPS_SOURCE_DIR` y usa el mismo actualizador con `--ref` en Linux o `-Ref` en Windows seguido de una etiqueta o commit revisado. La copia local usa la ruta de origen guardada si no indicas otra. Para cambiar la URL pública que verifican las actualizaciones, define `MDHAPS_SITE_URL`.

Para la API independiente, cree la imagen desde la raíz del proyecto. El ejemplo usa Python 3.12. Monte volúmenes persistentes para datos, configuración, archivos subidos y copias. Pase los datos de conexión y ambas claves secretas por variables de entorno. El servicio de ejemplo para Linux ejecuta `core/api/start.sh` con `ENVIRONMENT=production`. Tras reiniciar compruebe `GET /api/health/ready`. Si la base no responde, se espera HTTP 503.

```sh
docker build -t mdhaps-api:2.0.0-rc.1 -f core/api/Dockerfile .
```

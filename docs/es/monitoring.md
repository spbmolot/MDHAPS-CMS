# Comprobaciones de versión y operaciones de guardia

Ejecuta `deploy/operations/monitor.py` con Python 3.11+ y `httpx` del entorno de la API. Comprueba la dirección HTTPS pública desde otra máquina fuera de la red del sitio. Todos los modos verifican el certificado y el nombre del host. Para una autoridad de certificación interna indica `--ca-file /path/to/ca.pem`. El archivo debe cubrir también al receptor de alertas. La opción explícita `--allow-loopback-http` sirve para pruebas locales en `127.0.0.1`, `::1` o `localhost`.

## Grupo de conexiones PostgreSQL

`GET /api/health/operations` incluye `database_pool`. Solicita `GET /api/health/operations/pool` con `operations:read` para obtener solo esa sección sin sondeos de red de búsqueda ni caché. SQLite devuelve `null`. Consulta los procesos directamente o agrupa resultados por instancia y PID. Los sondeos también usan la base de datos para autorizar el acceso. Si se agotan las conexiones, revisa también el número de HTTP 503 y las entradas `Database pool timeout` del registro.

- `size` es el número normal de conexiones. `in_use` y `peak_in_use` incluyen las adicionales. `waiting` indica cuántos clientes esperan ahora. `timeouts` acumula los fallos por tiempo de espera agotado.
- `acquire` mide todo el intento de obtener conexión, incluidas la apertura y la comprobación de disponibilidad de la base. `wait` mide solo esperas bloqueantes cuando se agota el grupo, incluidas cancelaciones y tiempos agotados. Cada sección contiene `total_ms`, `max_ms` y recuentos por intervalo en `counts`. Los límites superiores de `bounds_ms` son inclusivos. El último intervalo cuenta valores superiores al último límite.
- Los contadores pertenecen a cada proceso. Resta dos instantáneas del mismo proceso y suma los intervalos correspondientes de todos los procesos. Los percentiles así calculados son límites superiores. Tras reiniciar empieza otra serie. Consulta las [pruebas de agregación del entorno de carga](../../tests/load/test_metrics.py).

El presupuesto de conexiones es `processes × (DB_POOL_SIZE + DB_POOL_MAX_OVERFLOW)`. Los valores predeterminados son 10 + 20 por proceso. Reserva capacidad de PostgreSQL para migraciones, copias, supervisión y dos versiones simultáneas en una transición. Al vencer `DB_POOL_TIMEOUT_SECONDS` (30 segundos por defecto), la API devuelve 503 con `Retry-After: 1`. Comprueba la versión actual del registro antes de reintentar una escritura.

## Pruebas de aceptación

Ejecuta desde la raíz de la versión. Una respuesta JSON correcta tiene `status` igual a `ok`. Dentro de `checks`, el valor `null` indica éxito. Cualquier fallo produce un código de salida distinto de cero.

```sh
python deploy/operations/monitor.py public --url https://cms.example.org
python deploy/operations/monitor.py accept --url https://stage.example.org
python deploy/operations/monitor.py peak --url https://stage.example.org --rps 5 --seconds 20 --concurrency 4 --p95-ms 1000
```

- `public` comprueba la portada, el acceso por `/admin`, el formulario `/admin/login`, los scripts y estilos locales de ambas compilaciones de Next.js, el estado HTTP y las dependencias en `/api/health/ready` y `/api/health/editorial`. Todas las solicitudes usan GET. Verifica además la ejecución de JavaScript en un navegador con Playwright.
- Tras superar la prueba `public`, el modo `accept` inicia sesión con cookies, comprueba el usuario antes y después de renovar la sesión, publica un `post` único, lo lee de forma anónima mediante la API y `/blog/{slug}` y, si la búsqueda está activa, espera a que aparezca el slug exacto en los resultados. Borra el registro, comprueba HTTP 404 por la API y cierra sesión. `MDHAPS_MONITOR_SEARCH_TIMEOUT` fija la espera de búsqueda en segundos, por defecto 30. Usa un entorno aislado con el tema predeterminado y receptores de webhooks de prueba. La publicación es visible para los lectores, activa plugins y deja registros de auditoría. Pasa `MDHAPS_MONITOR_EMAIL` y `MDHAPS_MONITOR_PASSWORD` de un editor exclusivo como secretos del proceso solo para esta ejecución. Si ves `verify cleanup of probe-…`, revisa manualmente el slug indicado.
- Ejecuta `peak` por separado en un entorno de pruebas autorizado. Usa la tasa total prevista y el límite p95 del sitio. El comando alterna solicitudes GET a la portada, el formulario de acceso, `/api/content/post?limit=1` y `/api/health/live`. Admite 1–100 solicitudes por segundo, 1–20 simultáneas y 1–120 segundos. El informe incluye el rendimiento real y p50, p95 y p99 en milisegundos. La prueba falla si se pierde un turno por estar ocupado el cliente, la respuesta está vacía, el estado HTTP difiere de 200, hay un error de red o p95 supera el límite. El ejemplo es una ejecución de control. Dimensiona el despliegue con datos de tráfico real y una prueba sostenida.

## Supervisión rutinaria

El ingeniero de guardia indicado en `MDHAPS_MONITOR_OWNER` responde primero. Configura el receptor HTTPS con un canal de guardia operativo antes de activar alertas. El ingeniero confirma la entrega, informa a los editores sobre restricciones de publicación y escala el incidente al responsable del servicio. Acuerda plazos de escalado y controla las comprobaciones omitidas independientemente del sitio.

Guarda la configuración fuera del repositorio y de las carpetas de versiones, legible solo por la cuenta de supervisión. A continuación se muestra un ejemplo para `/etc/mdhaps/monitor.json`. En Windows usa rutas absolutas con barras normales, como `D:/Sites/mdhaps/config/.last-offsite-backup.json`. Las variables de entorno prevalecen sobre campos JSON homónimos. Los argumentos `--url`, `--ca-file` y `--config` tienen prioridad.

```json
{
  "MDHAPS_MONITOR_URL": "https://cms.example.org",
  "MDHAPS_MONITOR_OWNER": "ops-on-call",
  "MDHAPS_MONITOR_ALERT_URL": "https://alerts.example.org/incoming/replace-me",
  "MDHAPS_MONITOR_API_KEY": "replace-with-operations-read-key",
  "MDHAPS_MONITOR_DISK": "/var/www/mdhaps",
  "MDHAPS_MONITOR_BACKUP_MARKER": "/var/www/mdhaps/config/.last-offsite-backup.json",
  "MDHAPS_MONITOR_STATE": "/var/lib/mdhaps-monitor/incidents.json"
}
```

Emite una clave con solo `operations:read`. El monitor la envía en `X-API-Key` únicamente para `GET /api/health/operations`. Las comprobaciones rutinarias no necesitan la contraseña del editor ni acceso al contenido de las copias. `DISK` y `BACKUP_MARKER` se refieren al sistema de archivos del equipo de supervisión. Ejecuta `check` en el servidor del sitio o monta el volumen de datos y el marcador en modo de solo lectura. Ejecuta `public` en un host externo independiente y configura alertas según su código de salida. Una prueba local puede pasar por alto problemas de rutas externas.

```sh
export MDHAPS_MONITOR_CONFIG=/etc/mdhaps/monitor.json
python deploy/operations/monitor.py test-alert
python deploy/operations/monitor.py check
```

`test-alert` envía dos solicitudes POST **reales** al receptor configurado con `test: true` y los estados `firing` y `resolved`. Confirma que el ingeniero vea tanto la apertura como la resolución del incidente. Para probar sin entrega externa ejecuta `python -m pytest tests/test_operations_monitor.py` desde `core/api`. Usa un receptor HTTPS local con certificado temporal y cubre el fallo de entrega y el reintento.

Programa `check --config /etc/mdhaps/monitor.json` cada minuto sin solapamientos. Usa un archivo de estado por sitio. En el fallo inicial y la recuperación, el receptor recibe JSON con `site`, `owner`, `check`, `status`, `detail`, `runbook`, `timestamp` y `test`. HTTP 2xx confirma la entrega. Las transiciones aceptadas se registran de forma atómica. Si el receptor no responde y persiste la condición, la siguiente comprobación reintenta la entrega. Perder acceso a métricas operativas deja abiertos los incidentes vigentes de esas métricas.

## Configura un planificador

Un operador puede activar la programación en un equipo de confianza. Ambos ejemplos ejecutan solo `check`, leen una configuración privada con `--config-only` e ignoran los valores del entorno. Usa las rutas reales al intérprete, al script y a la configuración. Nunca pongas contraseñas ni claves en las descripciones de tareas, archivos de unidad o líneas de comandos. Rellena una **copia** del [JSON de ejemplo](../../deploy/operations/monitor.example.json). Comprueba `test-alert` y `check` antes de activar la programación.

### Linux

Crea una cuenta de sistema exclusiva y el grupo correspondiente `mdhaps-monitor` sin inicio de sesión interactivo. Asigna a `/etc/mdhaps/monitor.json` el propietario `root:mdhaps-monitor` y los permisos `0640`. Permite al grupo atravesar los directorios. Comprueba que el servicio pueda leer el marcador de copia externa y ejecutar Python desde el entorno virtual. systemd crea una carpeta de estado privada en `/var/lib/mdhaps-monitor`. Ejecuta estos comandos desde la raíz de instalación en el host elegido.

```sh
sudo install -m 0644 deploy/operations/mdhaps-monitor.service deploy/operations/mdhaps-monitor.timer /etc/systemd/system/
sudo systemd-analyze verify /etc/systemd/system/mdhaps-monitor.service /etc/systemd/system/mdhaps-monitor.timer
sudo systemctl daemon-reload
sudo systemctl enable --now mdhaps-monitor.timer
systemctl list-timers mdhaps-monitor.timer
sudo journalctl -u mdhaps-monitor.service -n 10
```

El temporizador arranca 30 segundos después del inicio del sistema y luego un minuto después de terminar la prueba anterior. Para detener la programación ejecuta `sudo systemctl disable --now mdhaps-monitor.timer`.

### Windows

La plantilla [mdhaps-monitor.xml](../../deploy/operations/mdhaps-monitor.xml) presupone una instalación en `C:\Sites\mdhaps`. Crea `C:\ProgramData\MDHAPS\monitor.json` y define `DISK` y `BACKUP_MARKER` para tu sitio, con `STATE` en una carpeta aparte como `C:/ProgramData/MDHAPS/state/incidents.json`. Limita la ACL de configuración a los administradores y a `LOCAL SERVICE` (SID `S-1-5-19`, lectura). Concede al servicio acceso de lectura al marcador y de modificación solo a la carpeta de estado. Revisa las rutas antes de ejecutar los comandos desde PowerShell con privilegios elevados.

```powershell
$definition = Get-Content -Raw -Encoding UTF8 deploy/operations/mdhaps-monitor.xml
Register-ScheduledTask -TaskName 'MDHAPS-Monitor' -Xml $definition
Get-ScheduledTaskInfo -TaskName 'MDHAPS-Monitor'
```

La tarea se ejecuta cada minuto y omite una ejecución si sigue activa la anterior. Consulta `LastTaskResult` para ver el último código de salida. Detén la programación con `Disable-ScheduledTask -TaskName 'MDHAPS-Monitor'`.

## Respuesta a incidentes

La tabla muestra sufijos de variables `MDHAPS_MONITOR_*`. Usa enteros positivos para los umbrales.

| Comprobación                     | Condición predeterminada y acción de guardia                                                                                                                                                                                                                                              |
| -------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `site`                           | Comprueba desde fuera el DNS y el certificado. Revisa el proxy, el servicio del tema y la disponibilidad de los recursos de `/_next/static/` de la versión actual.                                                                                                                        |
| `admin`                          | Comprueba las rutas a `/admin`, al formulario de acceso y a `/admin/_next/static/`. Recompila el panel con `ADMIN_BASE_PATH=/admin` si las URL de recursos apuntan a la raíz.                                                                                                             |
| `api`                            | Revisa API, PostgreSQL y migración aplicada. Si falló una actualización, mantén el tráfico en pausa y sigue el [plan de reversión](recovery.md).                                                                                                                                          |
| `editorial`, `redis`             | Comprueba el acceso de la API a Redis y a la base de datos. Restaura el almacén de sesiones y repite la prueba editorial. Comprueba aparte el acceso público.                                                                                                                             |
| `operations`                     | Revisa la API y los permisos de la clave y de quien la emitió. Para 401/403 comprueba caducidad y revocación de la clave.                                                                                                                                                                 |
| `scheduler`                      | La demora de publicación o retirada llegó a `SCHEDULER_LAG` (120 segundos). Revisa reloj, conexión del planificador a la base y registros. Verifica el estado de los registros vencidos.                                                                                                  |
| `search`, `theme`, `meilisearch` | La búsqueda no está disponible, una cola alcanzó `QUEUE_LIMIT` (100 tareas) o la más antigua esperó `QUEUE_AGE` (300 segundos). Comprueba Meilisearch, la ruta de revalidación y los registros de API. Luego [revisa la cola y reintenta tareas](troubleshooting.md).                     |
| `webhooks`                       | Hubo fallos definitivos en la última hora o quedan pendientes `WEBHOOK_LIMIT` (100 entregas incluidos reintentos). Revisa las respuestas del receptor en el historial de entrega y restaura el controlador. Coordina reintentos con el receptor para evitar duplicados.                   |
| `disk`                           | Queda libre menos de `DISK_MIN_PERCENT` (10%) del volumen. Comprueba el crecimiento y rotación de archivos, amplía el volumen y conserva una copia verificada antes de limpiar.                                                                                                           |
| `backup`                         | El marcador de copia externa verificada falta, está dañado, tiene fecha futura o lleva al menos `BACKUP_MAX_HOURS` (30 horas) sin renovarse. Revisa registros de copias, hora y disponibilidad del almacenamiento. Después [repite la exportación y prueba la recuperación](recovery.md). |
| `test`, `alerts`                 | Confirma las dos entregas de prueba. Si fallan, comprueba TLS, la dirección del receptor, el permiso de escritura del estado y la disponibilidad del canal de alertas.                                                                                                                    |

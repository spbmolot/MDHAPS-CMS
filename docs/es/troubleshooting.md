# Solución de problemas

Anota la versión o commit instalado, la hora con zona horaria, la dirección y el idioma afectados, el estado HTTP, el identificador de solicitud y la última operación correcta. Elimina cookies, tokens, URL de bases de datos, datos personales y secretos de los registros antes de compartirlos. Conserva la configuración original y una copia verificada antes de realizar cambios.

## Identifica dónde falla

Usa estos comandos en una copia de desarrollo. En un sitio desplegado sustituye el origen local por el HTTPS público y compara la respuesta pública con una solicitud a la API interna en el servidor. Sustituye el puerto si elegiste otro.

```bash
node --version
pnpm --version
python3 --version
curl -i http://127.0.0.1:8020/api/health/live
curl -i http://127.0.0.1:8020/api/health/ready
curl -i http://127.0.0.1:8020/api/health/editorial
```

```powershell
node --version
pnpm --version
py -3.12 --version
curl.exe -i http://127.0.0.1:8020/api/health/live
curl.exe -i http://127.0.0.1:8020/api/health/ready
curl.exe -i http://127.0.0.1:8020/api/health/editorial
```

| Síntoma | Primeras comprobaciones |
| --------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| `/api/health/live` no responde | Comprueba puerto, proceso de API, intérprete, dependencias instaladas y registro de arranque. |
| `/api/health/ready` devuelve `503` | Verifica base de datos y credenciales, permiso de escritura en la carpeta de datos de SQLite o conexiones disponibles de PostgreSQL. |
| `/api/health/editorial` devuelve `503` | Si la base está lista, comprueba dirección, credenciales y disponibilidad de Redis. |
| La prueba local funciona y la URL pública falla | Comprueba DNS, certificado, rutas del proxy y direcciones de escucha de servicios. Revisa los registros de nginx o IIS. |
| Solo falla la administración | Comprueba `/admin/login` en producción, la ruta base configurada, el origen HTTPS de confianza, Redis y la gestión de cookies. |
| Solo falla la búsqueda | Revisa Meilisearch y el índice. Su disponibilidad es independiente de la de la base de datos para acceso público. |

## Fallos de instalación y compilación

- Ejecuta `node install.js --check` en una carpeta de código limpia. Si detecta un archivo `core/api/.env` no gestionado, consérvalo. Para instalaciones locales existentes usa `node start.js --check`. Una instalación nueva necesita una carpeta aparte.
- Usa Node.js `>=24.24.0 <25`, pnpm `8.15.0` y Python `3.12`. Si el iniciador de Python elige otra versión, apunta `MDHAPS_PYTHON` al ejecutable correcto. Un entorno `.venv` existente puede seguir apuntando a una instalación antigua. Revisa su intérprete antes de reparar dependencias.
- Si falla la verificación del archivo de bloqueo, confirma que todos los archivos `package.json` y `pnpm-lock.yaml` sean de la misma versión. Mantén `--frozen-lockfile` activo. Comprueba el espacio libre en la carpeta temporal del sistema y en los volúmenes del proyecto y de la caché de dependencias.
- Si falta `@mdhaps/sdk`, instala el espacio de trabajo desde la raíz y compila el SDK antes de iniciar cualquiera de las interfaces. Si Windows indica `Missing ActionQueueContext`, detén los procesos de desarrollo afectados, vuelve a abrir el repositorio con la letra de unidad en mayúscula y reinicia con webpack. Si hay fragmentos obsoletos, aparta solo la carpeta `.next` de la aplicación detenida antes de recompilar.

```sh
pnpm install --frozen-lockfile
pnpm --filter @mdhaps/sdk build
node start.js --check
```

## Conflictos de puertos y Redis

Detén solo procesos propios o elige tres puertos distintos en un terminal dedicado. Usa las mismas variables al comprobar e iniciar. Estos ejemplos solo cambian el iniciador local y conservan el puerto de Redis.

```bash
export API_PORT=8040 ADMIN_PORT=3021 THEME_PORT=3020
node start.js --check && node start.js
```

```powershell
$env:API_PORT = '8040'
$env:ADMIN_PORT = '3021'
$env:THEME_PORT = '3020'
node start.js --check
if ($LASTEXITCODE -eq 0) { node start.js }
```

Si usas el Redis incluido, verifica el contenedor y la respuesta `PONG`. Para una instancia externa comprueba el valor de `REDIS_URL` con su operador. Conserva las demás sesiones y los datos de la cola. Vaciar toda una base Redis puede afectar a otros sitios.

```sh
docker compose ps redis
docker compose up -d --wait redis
docker compose exec -T redis redis-cli ping
```

## Inicio de sesión, publicación y multimedia

- Tras varios fallos de acceso, deja de reintentar y espera a que finalice el bloqueo configurado. El límite por defecto es de cinco fallos por par de IP y correo en 15 minutos. Comprueba la dirección original de administrador. Repetir la instalación no restablece una contraseña existente.
- Ante `401` tras un cambio de sesión, vuelve a entrar. Ante `403` comprueba los [permisos](roles.md) de la cuenta, el origen exacto del navegador y la configuración HTTPS de producción. Si solo falla la interfaz de producción, comprueba `ADMIN_BASE_PATH=/admin` al compilar y al ejecutar. Recompila si cambias `NEXT_PUBLIC_API_URL`.
- El sitio, Studio y el panel de administración vuelven a consultar el perfil solo si se interrumpe la conexión al enviar una selección. Si ya se guardó o cambió la cuenta, no se vuelve a enviar. Si se mantienen los valores anteriores, se permite un único reintento condicional dentro del plazo original.
- Si no se guarda el tema o el idioma, compruebe la cuenta y el valor actual. Puede volver a intentarlo manualmente, incluso desde la cabecera del panel de administración. Este mecanismo no repite las solicitudes `POST` de envío de formularios, analítica o publicación.
- Para una página desactualizada, confirma primero el estado de publicación y el idioma. Compara `THEME_REVALIDATE_URL`, el secreto compartido `REVALIDATE_SECRET` y el tema activo. En Studio sin revalidación comprueba `THEME_RUNTIME_URL`. Revisa las tareas pendientes en el panel antes de reintentar operaciones fallidas.
- Si una carga devuelve `404`, compara `UPLOADS_DIR` con la asignación del proxy para `/uploads/`. En estructuras antiguas revisa `python scripts/migrate_uploads.py --dry-run` en el entorno de la API. Examina el plan y haz una copia antes de mover archivos.
- Si un hook de plugin bloquea el guardado, revisa los registros de plugin-host, la coincidencia de `PLUGIN_HOST_SECRET` y la versión aprobada en `plugins/approved.json`. Reinicia el servicio al cambiar el código del plugin y sincroniza el registro en el panel.
- Para comprobar `SameSite=Strict` en Windows, instale con `pnpm exec playwright install webkit` el navegador correspondiente a la versión fijada de Playwright. Ejecute `node tests/compatibility/browser_cookie_check.mjs webkit` desde la raíz del proyecto. Un servidor local comprueba qué cookies llegan al navegar desde otro sitio.
- Si el navegador no puede leer el archivo de exportación, comprueba el acceso y vuelve a seleccionarlo. En caso de `NotFoundError`, el panel vuelve a leerlo una sola vez tras 80 ms. El archivo permanece en tu equipo hasta que se completa la lectura y se valida la codificación UTF-8. Si sales de la página durante la lectura, se cancela la vista previa.
- Si la vista previa de Default devuelve `HTTP 500` detrás de un proxy, compruebe que HTTPS termine en el proxy y que la conexión al servidor del tema use el protocolo de ese servidor. Vuelva a compilar y reinicie el tema. Oculte `preview_token` en los registros.
- La URL pública de un borrador no debe guardar en caché la respuesta `404`. Al retirar una publicación, el texto anterior puede seguir visible hasta que se invalide la caché. Consulte la cola del tema en `/api/health/operations` y abra la URL sin iniciar sesión.

## Revisa servicios y esquema

Los ejemplos usan las carpetas predeterminadas de servicios. Comprueba la revisión y compárala con la última migración de la versión. Los comandos leen la revisión actual. Programa la [actualización estándar](production.md) y prepara la [recuperación](recovery.md) antes de aplicar una migración. Evita marcar la base como actualizada manualmente.

```bash
cd /var/www/mdhaps/core/api
sudo venv/bin/python -m alembic current
sudo venv/bin/python -m alembic heads
sudo journalctl -u mdhaps-api -u mdhaps-plugins -n 80 --no-pager
sudo systemctl status mdhaps-backup.timer --no-pager
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
.\venv\Scripts\python.exe -m alembic current
.\venv\Scripts\python.exe -m alembic heads
Get-Content -LiteralPath 'C:\Sites\mdhaps\logs\mdhaps-api.log' -Tail 80
Get-ScheduledTaskInfo -TaskName 'MDHAPS backup'
```

Ante `503` repetidos bajo carga, consulta `/api/health/operations/pool` con `operations:read`. Revisa las conexiones en espera, los tiempos de espera y el total de conexiones disponibles entre procesos. En catálogos grandes la primera [auditoría SEO](seo.md) puede tardar minutos. Comprueba el progreso antes de forzar una actualización. Ante errores de búsqueda revisa la [configuración de búsqueda](search.md) antes de reconstruir índices.

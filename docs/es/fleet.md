# Gestión de sitios de clientes

## Separa los entornos de los clientes

Define `FLEET_DIR` solo en la API de la agencia. Usa una ruta absoluta con acceso restringido fuera del repositorio y las cargas públicas. Reinicia la API. Una sola instalación de agencia controla el registro. Asigna a cada cliente su propia base de datos, secretos, cargas, puertos e instancias de Redis y búsqueda. Los nombres de índices de búsqueda pueden coincidir entre sitios.

1. Abre `/sites` como `admin` o `super_admin` con `users:manage` y `settings:manage`. En Identidad de marca, configura el nombre de la agencia, el color de acento y el logotipo opcional. El diseño de cada sitio y las preferencias personales son independientes.
2. Elige la plantilla inicial de revista o Studio. Asigna al proyecto un código único como `forma-studio`. Comprueba los puertos generados en `sites/forma-studio/instance.json` y recupera de forma privada las credenciales iniciales de `private/forma-studio.json` dentro del registro. Cambia la contraseña al entrar por primera vez.
3. Prepara un Redis aislado. Este ejemplo de PowerShell presupone una instancia local lista en el puerto 6388 y un sitio nuevo en la carpeta indicada. Espera al mensaje de disponibilidad y comprueba el sitio desde la consola.

```powershell
$env:FLEET_DIR = 'D:\MDHAPS-Agency'
$site = Join-Path $env:FLEET_DIR 'sites/forma-studio'
$env:SITE_REDIS_URL = 'redis://127.0.0.1:6388/0'
$py = '.\.venv\Scripts\python.exe'
& $py deploy/installers/fleet_site.py prepare --site $site
& $py deploy/installers/fleet_site.py run --site $site --redis-url $env:SITE_REDIS_URL
```

## Delegación y operaciones

Crea una cuenta en Acceso. Selecciona el cliente y guarda la asignación. El rol `fleet_client` muestra resúmenes de los sitios asignados. Para editar contenido se necesita otro rol dentro del sitio. Entra como cliente restringido y verifica que no pueda acceder a otros sitios, copias de seguridad ni acciones del operador.

Usa Comprobar todos para verificar servicios, versiones, última copia de seguridad e historial de operaciones. Antes de actualizar el CMS, el tema o los plugins, haz una copia del sitio y después verifica el resultado. Registrar un dominio no acredita su propiedad. Para el lanzamiento público configura DNS, procesos de producción y TLS, revisa el fragmento de configuración del proxy y aplícalo tras cada cambio de dominio. El iniciador local es para desarrollo. Consulta [despliegue en el servidor](production.md) y [recuperación](recovery.md).

## Actualizar un grupo de sitios

Indique en `FLEET_RELEASE_DIR` el directorio de una versión verificada. Compruebe los sitios y seleccione entre uno y diez en el orden deseado. Primero se actualiza un sitio, después hasta tres y por último hasta seis. Confirme cada grupo siguiente. Los sitios se actualizan uno a uno. Si cambian los archivos de la versión o falla una comprobación, la cola se detiene antes del sitio siguiente.

La ficha muestra la versión del CMS, el dominio, el certificado y las operaciones disponibles. Para SQLite use `data/site.db`. Para PostgreSQL asigne una base de datos y un rol exclusivos, configure `DATABASE_URL` en `core/api/.env` con el prefijo `postgresql+asyncpg://` e instale las herramientas cliente de PostgreSQL. Si la versión cambia las migraciones de PostgreSQL, actualice el esquema por separado durante el mantenimiento. Fleet se detiene antes de sustituir el código.

Antes de actualizar cada sitio del grupo, Fleet crea una copia y prueba la restauración. También puede iniciar la prueba por separado. Se comprueban la base de datos, los archivos multimedia, la configuración, las correspondencias de importación, la búsqueda, el inicio de sesión, una publicación de prueba y el envío de un formulario. Fleet guarda la fecha y la duración de la última prueba correcta y la antigüedad de la copia al iniciarla. Este valor estima el intervalo de posible pérdida de datos. Por defecto, la prueba usa un proceso independiente y una base temporal. Si la búsqueda está activa, instale `meilisearch` en el servidor de prueba.

Para probar en otro servidor, asigne a `FLEET_RECOVERY_RUNNER` la ruta absoluta de un programa de confianza. Debe transmitir el archivo por un canal seguro a la entrada estándar del primer comando de abajo y devolver solo su JSON. La copia contiene secretos. Los dominios públicos requieren un observador independiente. Indique en `FLEET_PROBE_RUNNER` un programa que ejecute de la misma forma el segundo comando desde una red externa. Sustituya el dominio por el suyo. El observador comprueba HTTPS, la portada, la disponibilidad de la API y su versión. El resultado caduca tras 15 minutos.

```bash
python -I deploy/installers/fleet_recovery.py
python -I deploy/installers/fleet_probe.py --allow www.example.org
```

Ejecute la restauración con una cuenta independiente sin privilegios. PostgreSQL requiere las herramientas de servidor en el equipo de prueba. Conserve los directorios predeterminados y claves únicas para cada sitio. Para un dominio, guarde la cadena de certificados en `tls/fullchain.pem` incluso con emisión automática. Si el proceso se interrumpe, revise manualmente el último sitio antes de empezar de nuevo.

Si hace falta reiniciar, compile y arranque el sitio actualizado y prosiga con la verificación. Si las solicitudes cambiaron después de la copia, guárdelas, compárelas con la copia, confirme la conciliación en la ficha e inicie otro grupo. Cancelar conserva los cambios realizados. Fleet nunca restaura automáticamente una base de datos anterior.

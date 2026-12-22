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

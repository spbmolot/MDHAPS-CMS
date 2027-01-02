# Instalación y actualización de MDHAPS

**`2.0.0-rc.1` es una versión candidata. Usa solo una copia de prueba aislada. Conserva el código anterior, haz una copia de seguridad de los datos y prueba la reversión antes de actualizar.**

Para desarrollar en una estación de trabajo, usa el iniciador local. Escucha en la interfaz de bucle local y ejecuta Next.js en modo de desarrollo. Para un sitio público, usa el instalador de Linux o Windows Server en un servidor dedicado. Estos scripts instalan paquetes, modifican la configuración de servicios y del proxy y pueden emitir un certificado.

## Elige el origen del código

Verifica la suma de comprobación del archivo local y extráelo en un directorio nuevo. Empieza en el directorio superior. Comprueba que `package.json` indique `2.0.0-rc.1`.

Si actualizas desde 1.9.1 o `2.0.0-beta.2`, migra la base de datos de `031` a `032`. Mide la duración de la migración `032` en una copia del sitio. Pausa las escrituras durante la actualización y reserva espacio en disco para la copia de seguridad y el índice de etiquetas.

```sh
cd mdhaps-2.0.0-rc.1
node -p "require('./package.json').version"
```

## Requisitos locales

- Node.js `>=24.24.0 <25`, pnpm `8.15.0`, Python `3.12` con `venv` y `pip`.
- Docker con Compose v2 compatible con `up --wait` o una instancia de Redis existente. Si usas una instancia independiente, define `MDHAPS_REDIS_URL` antes de la comprobación. Redis es necesario para las sesiones de administración.
- Acceso de red a los registros de dependencias y permiso de escritura en el directorio de trabajo. En Windows usa la letra de unidad en mayúscula, como en `D:\Projects\MDHAPS-CMS`.
- SQLite está incluido. PostgreSQL requiere una base de datos existente y un usuario con permisos para crear y migrar su esquema.

Si hace falta, instala la versión fijada de pnpm. Este comando global de npm modifica el gestor de paquetes del equipo. Si la detección automática elige el intérprete equivocado, indica la ruta al ejecutable de Python en `MDHAPS_PYTHON`.

```sh
npm install -g pnpm@8.15.0
node install.js --check
```

La comprobación previa lee el árbol de código fuente y comprueba las versiones de las herramientas. No instala paquetes, crea bases de datos, inicia contenedores ni conecta con bases externas. Verifica que el servicio de Docker esté en marcha antes de instalar.

## Primera ejecución local

```sh
node install.js
node start.js --check
node start.js
```

Cuando se solicite, introduce el correo del administrador y una contraseña única de al menos 8 caracteres y como máximo 72 bytes en UTF-8. El instalador pide confirmación y oculta la contraseña al escribirla.

1. El instalador crea `.venv`, instala las dependencias de `core/api/requirements.txt` y `pnpm-lock.yaml` y compila el SDK.
2. Si no se especifica una URL de Redis externa, Compose inicia solo Redis en `127.0.0.1:6381`. La instalación crea `core/api/.env` con secretos aleatorios de aplicación, sesión y revalidación. Mantén este archivo en privado.
3. El instalador comprueba Redis, aplica las mismas migraciones y crea los mismos roles y administrador que `core/api/app/db/init_db.py`. La base de datos local predeterminada es `data/mdhaps.db`.
4. `node start.js --check` comprueba los archivos instalados, los puertos libres, la configuración de la API y Redis. El iniciador espera a que responda `/api/health/editorial` antes de iniciar las dos interfaces web. La primera solicitud de una página puede tardar más mientras Next.js la compila.

| Componente | URL predeterminada | Variable de puerto |
| --------- | -------------------------------------------------------- | ------------- |
| Sitio | [http://127.0.0.1:3010](http://127.0.0.1:3010) | `THEME_PORT` |
| Administración | [http://127.0.0.1:3011](http://127.0.0.1:3011) | `ADMIN_PORT` |
| API | [http://127.0.0.1:8020/docs](http://127.0.0.1:8020/docs) | `API_PORT` |

Usa siempre el mismo nombre de host para la administración y la API. Al arrancar, el iniciador lee el tema activo de `config/theme-settings.json`. El tema predeterminado usa el puerto `3010` y Studio el `3012`. Pulsa `Ctrl+C` para detener el iniciador. Los servicios de Compose siguen funcionando. Para detener solo el Redis incluido tras cerrarse la API, usa `docker compose stop redis`. Para volver a iniciarlo, ejecuta `docker compose up -d --wait redis`.

## Instalar Studio con contenido de ejemplo

En un sitio nuevo, elige Studio antes de la primera instalación. La base de datos y el directorio de configuración deben estar vacíos. El instalador crea seis contenidos y 54 traducciones. Abre [Studio](http://127.0.0.1:3012/services/house?lang=ar) y comprueba la lectura de derecha a izquierda. Al reinstalar se conservan los cambios. Omite esta opción para un sitio estándar.

```sh
node install.js --check --theme studio
node install.js --theme studio
node start.js --check
node start.js
```

## Automatización local

Proporciona `MDHAPS_ADMIN_EMAIL` y `MDHAPS_ADMIN_PASSWORD` en el entorno del paso de instalación. Evita que la contraseña aparezca en el historial del terminal, los registros o los archivos del repositorio. En un terminal interactivo puedes introducirla de forma oculta solo para este paso. En CI, inyecta ambos valores desde el almacén de secretos y ejecuta `node install.js --yes` directamente. Si falta alguna credencial, se produce un error antes de instalar las dependencias.

```bash
(
  export MDHAPS_ADMIN_EMAIL=admin@example.com
  read -rsp 'Administrator password: ' MDHAPS_ADMIN_PASSWORD
  export MDHAPS_ADMIN_PASSWORD
  node install.js --yes
)
```

```powershell
$env:MDHAPS_ADMIN_EMAIL = 'admin@example.com'
$secret = Read-Host 'Administrator password' -AsSecureString
try {
    $env:MDHAPS_ADMIN_PASSWORD = [Net.NetworkCredential]::new('', $secret).Password
    node install.js --yes
    if ($LASTEXITCODE) { throw 'Installation failed' }
} finally {
    Remove-Item Env:\MDHAPS_ADMIN_PASSWORD -ErrorAction SilentlyContinue
    $secret.Dispose()
}
```

| Opción | Ejemplo | Efecto |
| --------------------- | ---------------------------------------------------------- | ------------------------------------------------------------------------------ |
| `MDHAPS_DATABASE_URL` | `postgresql+asyncpg://user:password@127.0.0.1:5432/mdhaps` | PostgreSQL para la instalación local. Usa codificación porcentual para las credenciales de la URL. |
| `MDHAPS_REDIS_URL` | `redis://127.0.0.1:6379/2` | Usa este Redis y omite Docker. Una instancia existente también admite `rediss://`. |
| `MDHAPS_PYTHON` | `C:\Python312\python.exe` | Intérprete que crea el entorno virtual. |

Repite la instalación con el mismo correo de administrador para reparar dependencias o migrar una copia de desarrollo local tras actualizar el código. Se conservan la contraseña y los secretos generados. El instalador rechaza un archivo `core/api/.env` creado a mano, una base SQLite sin asociar o una URL de conexión distinta en una instalación administrada. Usa una carpeta vacía para un sitio nuevo. Guarda por separado los datos y las credenciales antes de cambiar de versión.

## Próximos pasos

Inicia sesión en la URL de administración y sigue la guía [Crea tu primer sitio](first-site.md). Para añadir servicios opcionales consulta [Búsqueda](search.md), [Analítica](analytics.md) y [Plugins](plugins.md). Consulta [Despliegue en el servidor](production.md) para automatizar la instalación y las actualizaciones del servidor, [Copias de seguridad y recuperación](recovery.md) para proteger los datos y [Solución de problemas](troubleshooting.md) si falla alguna comprobación.

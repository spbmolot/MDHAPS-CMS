# Configuración y límites entre servicios

## Qué proceso lee cada valor

Guarda los ajustes de la API en `core/api/.env` o en el entorno del servicio. Excluye los valores de producción de los archivos de distribución. Reinicia el proceso afectado tras hacer cambios. Toda variable con prefijo `NEXT_PUBLIC_` es visible en el navegador y puede quedar incrustada al compilar. Nunca uses ese prefijo en credenciales. Consulta [la lista completa de variables](routes.md).

| Proceso | Ajustes y comprobaciones |
| ------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| API | `ENVIRONMENT`, `DEBUG`, `API_HOST`, `API_PORT`. Despliega con ajustes de producción y depuración desactivada. Escucha solo en la interfaz prevista. |
| Sesiones de API | `SECRET_KEY` y `JWT_SECRET_KEY`. Genera dos valores aleatorios independientes de al menos 32 caracteres. Usa los mismos valores en todos los procesos de trabajo. Prevé una nueva autenticación al rotarlos. |
| Datos | `DATABASE_URL`, `REDIS_URL`, `CONFIG_DIR`, `UPLOADS_DIR`, `BACKUPS_DIR`. Usa rutas absolutas coherentes en la API, el planificador y las tareas de mantenimiento. |
| Compilación del panel | `ADMIN_BASE_PATH` suele ser `/admin` en producción. Define `NEXT_PUBLIC_API_URL` con el origen público de la API o déjalo vacío para acceso desde el mismo origen. Recompila si cambia alguno. |
| Ejecución del tema | `MDHAPS_API_URL` es una URL del servidor que incluye `/api` y prevalece sobre la URL de compilación al configurar el SDK en el servidor. Usa el mismo `REVALIDATE_SECRET` en ambos lados y define `THEME_REVALIDATE_URL` en la API. |

## Ejemplos de conexiones locales

El siguiente ejemplo supone que la API se ejecuta desde `core/api` y que Redis del repositorio usa el puerto 6381. Usa el instalador local la primera vez. Conserva los secretos existentes al actualizar.

```dotenv
DATABASE_URL=sqlite+aiosqlite:///../../data/mdhaps.db
REDIS_URL=redis://127.0.0.1:6381/0
CORS_ORIGINS=["http://127.0.0.1:3010","http://127.0.0.1:3011"]
ADMIN_ORIGINS=["http://127.0.0.1:3011"]
APPEARANCE_ORIGINS=["http://127.0.0.1:3010"]
THEME_REVALIDATE_URL=http://127.0.0.1:3010/api/revalidate
```

Para PostgreSQL usa el esquema `postgresql+asyncpg` y codifica las credenciales en las URL. Reserva conexiones para mantenimiento. El límite del grupo de conexiones de la API es el número de procesos multiplicado por la suma de `DB_POOL_SIZE` y `DB_POOL_MAX_OVERFLOW` por proceso. Supervisa `GET /api/health/operations/pool` antes de elevar los límites.

## Supervisión opcional con Grafana

Antes de iniciar la pila de supervisión independiente, pasa `GF_SECURITY_ADMIN_PASSWORD` a Docker Compose mediante el entorno o un archivo de entorno fuera del control de versiones. Usa una contraseña única. Grafana la usa al inicializar una nueva base de datos. En instalaciones existentes, cambia la contraseña en Grafana.

```sh
docker compose -f infra/docker/docker-compose.observability.yml up -d
docker compose -f infra/docker/docker-compose.observability.yml ps
```

La pila publica los puertos en `127.0.0.1`. Abre Grafana en el host con el puerto indicado por Compose.

## Valida el despliegue

1. Configura `ALLOWED_HOSTS` con los nombres de host reales e indica los orígenes de navegador de confianza con esquema y puerto. Usa el mismo host para cookies. Acepta reenvío solo del proxy de confianza. Mantén fuera de la red pública la base de datos, Redis, la búsqueda y el servidor de plugins.
2. Comprueba `GET /api/health/live` y `GET /api/health/editorial`. Inicia sesión, recarga una página, guarda un borrador y abre la vista previa. Desconectar Redis afecta a la renovación, la revocación y los límites de frecuencia. Verifica las dependencias antes de dar acceso.
3. Activa los servicios opcionales de [búsqueda](search.md), [analítica](analytics.md), [formularios](forms.md) y [plugins](plugins.md) uno por uno. Comprueba una operación real de prueba y revisa los registros antes de activar el siguiente.

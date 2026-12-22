# Búsqueda e indexación

## Activa la búsqueda por palabras clave

Con `SEARCH_ENABLED=false` la API devuelve 503 en las búsquedas. Omite las comprobaciones del servicio y las tareas de indexación nuevas y pausa las pendientes. Si la búsqueda está activa y falla Meilisearch, la supervisión avisa del fallo y los cambios se acumulan en la cola. Inicia el contenedor local desde la raíz del proyecto y comprueba su estado.

```sh
docker compose up -d meilisearch
curl http://127.0.0.1:7710/health
```

Para una API en el host, añade estos ajustes a `core/api/.env` y reinicia el proceso. Compose local solo expone un puerto en la interfaz de bucle local. En un servidor, configura la autenticación de Meilisearch, pasa la clave `MEILISEARCH_MASTER_KEY` correspondiente solo al servidor y bloquea el acceso directo del navegador. Usa instancias de búsqueda independientes para sitios distintos.

```dotenv
SEARCH_ENABLED=true
MEILISEARCH_URL=http://127.0.0.1:7710
MEILISEARCH_REINDEX_TIMEOUT_SECONDS=300
```

Para contenido existente, ejecuta una reindexación completa desde `core/api` con el entorno Python activo. Usa la misma base de datos y ajustes de búsqueda que la API en ejecución. Primero confirma los hosts de destino y el espacio libre para índices temporales.

```sh
python scripts/reindex_search.py
```

Para un solo tipo, como entradas de blog, sustituye el comando completo por `python scripts/reindex_search.py --type post`. El sistema crea índices separados y los intercambia tras procesarlos correctamente. Evita reindexaciones simultáneas en el mismo sitio. Si la cola está ocupada, revísala en la configuración y deja terminar la tarea activa.

## Comprueba los resultados

Cada combinación de tipo de contenido e idioma tiene su índice. El idioma predeterminado usa el original. Para resultados públicos en otro idioma, tanto el original como la traducción deben estar publicados. Mientras la traducción esté pendiente, los visitantes pueden encontrar el original en el idioma predeterminado. Las solicitudes sin `locale` usan el idioma predeterminado activo. Confirma que esté configurado.

Para probar, publica un `post` con la palabra garden en el título. Activa inglés y publica la traducción inglesa si no es el idioma predeterminado. Haz las solicitudes sin sesión de editor. En Windows puedes usar `curl.exe` en estos ejemplos.

```sh
curl "http://127.0.0.1:8020/api/search?q=garden&locale=en&content_type=post&limit=10&offset=0"
curl "http://127.0.0.1:8020/api/search/suggest?q=gard&locale=en&limit=5"
```

- Compara `hits` con los registros publicados. La API pública contrasta los resultados con la base de datos. Una coincidencia obsoleta puede desaparecer hasta que se actualice el índice. Los editores con acceso a borradores pueden ver resultados distintos.
- Ajusta `limit` entre 1 y 100 registros y elige la posición inicial con `offset`. El recuento `total` es estimado. El límite predeterminado de 1000 coincidencias por índice impide usar la respuesta para contar todo el catálogo.
- El campo `processing_time_ms` indica el tiempo de procesamiento de la búsqueda. Mide la solicitud HTTP completa para obtener la latencia percibida. Revisa las búsquedas frecuentes sin resultados en [Analítica](analytics.md).

## Búsqueda híbrida y vectorial

Por defecto se buscan palabras clave. Para comparar con la búsqueda semántica, prepara un laboratorio aparte con Meilisearch 1.13.3 de Compose y Ollama local. Descarga el modelo en la máquina que ejecuta Ollama.

```sh
ollama pull bge-m3
```

Estos ajustes presuponen Docker Desktop con Ollama en el host. Usa una dirección accesible desde Meilisearch. En Linux puede ser una dirección de una red privada de contenedores. Verifica la conexión al servicio del modelo, reinicia la API y reindexa. Generar vectores para un archivo grande puede llevar bastante tiempo.

```dotenv
SEARCH_SEMANTIC_ENABLED=true
SEARCH_SEMANTIC_PROVIDER=ollama
SEARCH_SEMANTIC_OLLAMA_URL=http://host.docker.internal:11434
SEARCH_SEMANTIC_MODEL=bge-m3
SEARCH_SEMANTIC_EMBEDDER=default
```

Compara la misma consulta para un solo `content_type` e idioma con varios valores de `semantic_ratio`. Cero usa solo palabras clave, uno elige búsqueda semántica y los valores intermedios combinan ambas. Un valor positivo exige un único índice.

```sh
curl "http://127.0.0.1:8020/api/search?q=courtyard&locale=en&content_type=post&semantic_ratio=0.5"
```

Para usar una API compatible de vectores, define `SEARCH_SEMANTIC_PROVIDER=openai`, `SEARCH_SEMANTIC_OPENAI_BASE_URL` y opcionalmente `SEARCH_SEMANTIC_OPENAI_API_KEY`. Elige un modelo disponible del proveedor. Define `SEARCH_SEMANTIC_DIMENSIONS` solo si conoces la dimensión exacta. **El proveedor recibe el texto de los documentos indexados, incluidos borradores, y las consultas de búsqueda.** Comprueba que puedes compartir estos datos antes de activarlo. Usa HTTPS en conexiones externas y restringe el acceso a las claves y copias de seguridad del servicio de búsqueda.

## Prueba piloto con dos sitios

Desde `core/api` en un equipo aislado con Docker y Python 3.12, crea un entorno aparte. El contenedor accede por red al servicio temporal del modelo. Este ejemplo de PowerShell deja modelos y resultados fuera del repositorio. Usa un archivo de salida nuevo por ejecución. Los datos de control usan consultas en inglés y ruso para dos sitios ficticios y un modelo local de CPU, `multilingual-e5-small`. Es un experimento independiente. Repite la evaluación con tus datos y modelo antes de modificar un sitio en producción.

```powershell
$run = Join-Path $env:TEMP ("mdhaps-pilot-" + [guid]::NewGuid())
python -m venv "$run/venv"
$py = "$run/venv/Scripts/python.exe"
& $py -m pip install -r requirements.txt -r scripts/pilot/requirements.txt
& $py -m scripts.pilot models --models "$run/models"
& $py -m scripts.pilot compare-search --models "$run/models" --ratio 0.5 --repeats 3 --out "$run/search.json"
```

Con datos propios, prepara al menos dos archivos siguiendo los ejemplos de [revista](../../core/api/scripts/pilot/corpora/journal.json) y [catálogo de servicios](../../core/api/scripts/pilot/corpora/studio.json). Elimina datos personales, asigna a `source` el valor `pilot`, indica un código de sitio único y enumera los documentos relevantes para cada consulta. Pasa las rutas con `--data`. Compara por sitio e idioma la proporción de consultas con un resultado relevante entre los cinco primeros (`hit_at_5`) y la latencia `p95_ms`. Revisa aparte las consultas sin respuesta adecuada.

## Solución de problemas

- Ante 400 revisa idioma activo, identificador del tipo y activación de la búsqueda semántica. Ante 422 comprueba los intervalos de parámetros y envía una consulta no vacía.
- Ante 503 revisa la dirección y clave de Meilisearch, la disponibilidad del modelo y los registros de la API. Tras arrancar el servicio de búsqueda, la API separa los reintentos de conexión al menos 30 segundos.
- Sin resultados, revisa el estado de publicación y la [traducción](translations.md) y después la sincronización. Reindexa al importar datos antiguos. Si tarda demasiado tras cambiar de modelo, revisa la carga del servicio y los registros de tareas antes de aumentar `MEILISEARCH_REINDEX_TIMEOUT_SECONDS`.

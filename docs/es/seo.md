# Auditoría SEO y mapa de dependencias

## Localiza y corrige un problema

Abre `/audit` con `content:read`, `versions:read` y `translations:read` en una sesión de usuario. El análisis inicial continúa al salir. El informe terminado sigue disponible durante el siguiente análisis. Espera al estado listo para decidir si puedes eliminar una página sin riesgos.

1. Elige el idioma y busca por título o dirección. Incluye borradores al investigar enlaces a registros sin publicar. Revisa por separado enlaces, metadatos, encabezados e idiomas ausentes o desactualizados. Los recuentos son de problemas y pueden superar el número de páginas.
2. Abre la fuente, corrige el original o la traducción, guarda y vuelve. Cambiar la dirección o la visibilidad puede exigir revisar otras páginas que enlazan a esta. Añadir un destino que faltaba puede reparar enlaces existentes.
3. En `/dependencies` revisa las referencias entrantes y salientes y las páginas afectadas indirectamente. Examina las revisiones privadas con un editor autorizado. Actualiza los enlaces de las páginas dependientes antes de eliminar y verifica el resultado.

## API en segundo plano

```http
GET /api/site-audit?background=true
GET /api/site-audit/status
GET /api/site-audit?background=true&group=links&page=1
GET /api/site-audit/impact/{content_id}?background=true
```

La primera respuesta con estado `202` indica el progreso. Consulta a intervalos crecientes hasta recibir `ready` o `failed`. Obtén el informe cuando cambie `generation`. En caso de error revisa el registro del servidor y envía `refresh=true` una sola vez para repetir el análisis completo. Consultar con actualización puede reiniciar tareas costosas repetidamente.

## Capacidad y límites

Tras el primer informe, cada proceso de la API consulta el registro de transacciones cada cinco segundos. Cambiar los idiomas, el dominio del sitio, el tema, el esquema, los formularios o los archivos multimedia, o procesar lotes muy grandes, puede exigir un análisis completo. Cada proceso tiene una caché local que se reconstruye al reiniciar. La auditoría examina el contenido almacenado. Valida por separado los códigos HTTP reales, las URL canónicas y los enlaces externos.

Al volver a abrir `/launch`, la API recalcula los recuentos de traducciones de las entradas modificadas. La auditoría SEO en segundo plano actualiza los grupos de títulos y enlaces afectados. Cada proceso mantiene su propia caché. La API comprueba los permisos en cada solicitud.

Con datos sintéticos de 100 000 registros en diez idiomas, un análisis completo tardó 234 segundos. Con consultas activas, un cambio apareció en el informe en 457–548 ms. La prueba final con 32 editores completó 1 152 solicitudes sin errores. El p95 global fue de 2 932 ms. Usa `tests/load/large_catalog.py` y `tests/load/editor_scale.py` solo con una base local desechable con prefijo `mdhaps_scale_`. Estas mediciones no garantizan la latencia en producción.

## Prueba de carga mixta en 2.0.0-rc.1

Use una copia independiente sin archivos `.env`. Necesita Python 3.12, Node.js 24, pnpm, Docker para Redis y PostgreSQL con `initdb`, `pg_ctl` y `createdb` en la ruta de búsqueda. Ejecute los comandos desde la raíz como usuario normal. Elija un nombre nuevo para el directorio de resultados.

Para `--mixed`, deje libres los puertos consecutivos de `127.0.0.1` que indica la tabla. La variable `MDHAPS_SCALE_BASE_PORT` define el puerto inicial `base` (65389 de forma predeterminada). En Windows, `--mixed --render-workers 2` necesita ocho puertos, por lo que el puerto inicial debe estar en el intervalo 1024–65528. En los demás modos se admite el intervalo 1024–65529.

| `--render-workers` | Puertos (`base=65389`) | Puertos (`base=41420`) | Default → API | Studio → API |
| --- | --- | --- | --- | --- |
| `0` (predeterminado) | 65389–65394 | 41420–41425 | `base+1` | `base+1` |
| `1` | 65389–65395 | 41420–41426 | `base+6` | `base+6` |
| `2` (Linux) | 65389–65395 | 41420–41426 | `base+6` | `base+6` |
| `2` (Windows) | 65389–65396 | 41420–41427 | `base+6` | `base+7` |

Si los puertos predeterminados están ocupados, configure `MDHAPS_SCALE_BASE_PORT=41420`, `NEXT_PUBLIC_API_URL=http://127.0.0.1:41421`, `NEXT_PUBLIC_SITE_URL=http://127.0.0.1:41422` antes de compilar y mantenga las variables en el mismo entorno hasta el final de la prueba. La API usa el primer puerto después del puerto base y el sitio usa el siguiente.

El entorno inicia instancias independientes de Meilisearch 1.13.3 y ClickHouse 24.8 en Docker. Para ejecutar Meilisearch localmente, añada a `scale_run.py` la opción `--meili-binary` con la ruta absoluta a un ejecutable de confianza de la versión 1.13.3.

```bash
pnpm install --frozen-lockfile
pnpm turbo run build --filter=@mdhaps/theme-default --filter=@mdhaps/theme-studio
python -m pip install -r tests/load/requirements.txt
python tests/load/scale_run.py --mixed --profile full --output measurements
python tests/load/scale_gate.py --require-mixed measurements/full.json
```

Use `--require-mixed` para comprobar la versión. Se requieren los dos temas, la búsqueda, la analítica, dos mediciones de la revisión previa al lanzamiento y el resultado `no_blockers_found` en `preflight-2.0.0.json`. El entorno de prueba registra el esquema de `examples/page-builder/content-types.json` antes de crear la página de Studio.

Compare la cantidad de páginas cargadas correctamente, solicitudes a `/api/analytics/collect`, respuestas `204` y filas de ClickHouse. El informe distingue los fallos de entrega (`view delivery`) de las diferencias en la base de datos (`analytics reconciliation`). Investigue ambos casos.

El campo `visitor_keepalive_s` del informe indica el límite de inactividad en la prueba de carga. El cliente HTTP compartido por los visitantes deja de reutilizar la conexión tras 2 s de inactividad, antes de que el servidor de la API la cierre a los 5 s. Se mantienen el tiempo de espera de 30 s y el límite de 100 conexiones, con hasta 20 inactivas. Los criterios de evaluación no cambian. La prueba no reintenta las solicitudes `POST` y cuenta todos los intentos y las visitas que no se pudieron enviar.

En cada serie mixta completa, cada editor debe guardar el contenido al menos 200 veces. Cada lector envía una de cada cuatro solicitudes a Studio. Cada visita simulada tiene su propio identificador. La comparación con ClickHouse revela omisiones y duplicados incluso si coinciden los totales. Al final se abre un artículo publicado en cada uno de los diez idiomas. Para repetir la comprobación, guarde `preflight-2.0.0.json` y `public-read.json` en el mismo directorio que `full.json`.

Guarda juntos los tres archivos sin modificarlos. El campo `evidence_sha256` de `full.json` vincula las mediciones a una sola ejecución. La comprobación con `--require-mixed` rechaza conjuntos antiguos incompletos y archivos de ejecuciones distintas. Compara `recovered_s` de la cola del sitio con `search_recovered_s` de la cola de búsqueda. Ambos indican cuánto se tardó en procesar las tareas pendientes al reiniciar. `mode_polls` cuenta las respuestas de estado por modo de auditoría SEO.

El entorno contiene 100 000 entradas, 820 000 traducciones en diez idiomas y una página adicional de Studio con bloques. Primero trabajan 32 editores y luego 64. Cada grupo realiza tres pruebas de 30 minutos con 1, 10 y 50 lectores simultáneos, respectivamente. La búsqueda, la analítica, el envío de formularios y la auditoría SEO en segundo plano funcionan en paralelo. Use `--profile quick` para el diagnóstico.

En cada prueba, el p95 no debe superar 1 s para listar y guardar, 3 s para publicar y 1,5 s para cargar HTML en cada tema, buscar y enviar formularios. La tasa de errores debe ser inferior al 0,1 % por tipo de operación. Contraste los contadores de ClickHouse y los índices de búsqueda. Deben conservarse todos los cambios y envíos confirmados, el informe SEO debe estar al día y las colas deben quedar vacías.

Inicie la prueba con tres procesos de la API. Dos atienden a los editores y el tercero recibe las demás solicitudes. Repita la prueba con dos procesos adicionales de Uvicorn para comparar los resultados. En nuestro entorno de pruebas de Windows, dos procesos que compartían un puerto dejaron de aceptar conexiones nuevas. Por eso, en este modo en Windows cada tema tiene su propio proceso y puerto. En Linux los dos procesos siguen compartiendo un puerto.

Solo las solicitudes del servidor de Next.js utilizan la dirección alternativa de la API mediante `MDHAPS_API_URL`. Las solicitudes del navegador y de la API pública, los formularios, la búsqueda, la analítica, el SEO y el proceso en segundo plano mantienen su configuración habitual. Reserve hasta diez conexiones de PostgreSQL por proceso adicional. Compare `render_listener_workers`, `render_workers` y `api_processes` en los informes. Los instaladores inician un único proceso de Uvicorn de forma predeterminada.

GitHub ejecuta la prueba de carga mixta con `--render-workers 2` antes de publicar la versión. Los umbrales son los mismos para ambas configuraciones.

```bash
python tests/load/scale_run.py --mixed --render-workers 2 --profile full --output measurements-split
python tests/load/scale_gate.py --require-mixed measurements-split/full.json
```

## Proceso independiente para la cola

Por defecto, la API procesa las tareas de búsqueda y caché del tema. Para separarlas, ejecute primero desde `core/api` el comando `python -m scripts.sync_worker` con `SYNC_EXTERNAL_WORKER=true`, la misma base y los canales configurados. Luego active la opción en todas las instancias de la API y reinícielas. El SEO sigue en la API. Para volver, desactive la opción y reinicie la API antes de detener el proceso independiente.

El entorno detiene el proceso de caché durante 30 segundos a mitad de cada prueba. Mida la antigüedad de la tarea más antigua y el tiempo desde el reinicio hasta que se procesen las tareas acumuladas. Antes de cada piloto acuerde el plazo de recuperación (RTO) y la pérdida de datos admisible (RPO).

## Resultados del ensayo de la versión 1.9

El equipo con Windows Server 2022 tenía 36 procesadores lógicos y 63,8 GiB de RAM. Se usaron PostgreSQL 17.6, Redis 7, Node.js 24.24.0, dos procesos de API para edición y uno para lectura y SEO. La tabla muestra el peor p95 de cada operación entre las tres pruebas, el máximo de la cola y la recuperación más lenta.

| Editores | Lista, ms | Guardado, ms | Publicación, ms | Formulario, ms | HTML, ms | Cola | Recuperación, s |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 32 | 190,52 | 147,61 | 172,23 | 981,48 | 5209,05 | 219 | 9,375 |
| 64 | 280,32 | 239,98 | 248,72 | 1047,34 | 5532,20 | 444 | 13,149 |

No hubo errores en 236 280 operaciones. Se verificaron 97 233 cambios y 1 081 solicitudes sin pérdidas ni duplicados. Un único cliente cargó HTML de forma secuencial sin los recursos del navegador. La selección de artículos vecinos y relacionados necesita optimización. Estas medidas no determinan la capacidad máxima.

## Revisión antes del lanzamiento

En la versión candidata 2.0 abra `/launch` como administrador en una copia aislada. Revise la última importación de WordPress no cancelada por origen y tipo, medios, enlaces, traducciones, versiones de formularios, entregas, aprobaciones, tema, complementos, cola y controles manuales. Corrija en la sección indicada y repita la revisión. Pruebe las redirecciones, envíe cada versión activa de formulario, confirme la recepción, verifique los permisos del cliente y restaure una copia.

Solo un superadministrador puede confirmar controles manuales, registrar excepciones a las advertencias autorizadas por el propietario o revocar decisiones. Guarde las pruebas aparte e introduzca una referencia como `QA-123`. Corrija los bloqueos. Revise las decisiones tras realizar cambios. El registro recoge la declaración del operador sin comprobar por sí mismo el consentimiento.

Descargue el informe HTML para el cliente. Incluye fecha, versión, estados y cantidades sin enlaces internos, datos de solicitudes, registros ni referencias. Revíselo antes de compartirlo. El lanzamiento, la publicación y el cambio de dominio son acciones independientes.

Por defecto, `POST /api/launch/decisions` guarda la decisión y devuelve `204` sin cuerpo de respuesta. Añada `?include_report=true` para recibir de inmediato el informe actualizado con el código `200`. Si el servidor devuelve `409`, vuelva a abrir el informe y compruebe el estado actual del elemento antes de decidir.

## Cuándo repetir las comprobaciones de lanzamiento

Tras cambiar el destinatario, envía una prueba desde cada versión afectada del formulario y confirma su recepción. Un canal desconectado bloquea la comprobación. Si cambia la dirección de una página de WordPress o el tema, prueba de nuevo las redirecciones en el navegador. Si cambian los roles o las asignaciones, revisa el acceso como cliente. Si al confirmar en `/launch` recibes `409`, actualiza el informe y revisa los puntos afectados.

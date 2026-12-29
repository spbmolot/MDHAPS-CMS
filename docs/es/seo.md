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

Con datos sintéticos de 100 000 registros en diez idiomas, un análisis completo tardó 234 segundos. Con consultas activas, un cambio apareció en el informe en 457–548 ms. La prueba final con 32 editores completó 1 152 solicitudes sin errores. El p95 global fue de 2 932 ms. Usa `tests/load/large_catalog.py` y `tests/load/editor_scale.py` solo con una base local desechable con prefijo `mdhaps_scale_`. Estas mediciones no garantizan la latencia en producción.

## Repetir la prueba de la versión 1.9

Use una copia independiente sin archivos `.env`. Necesita Python 3.12, Node.js 24, pnpm, Docker para Redis y PostgreSQL con `initdb`, `pg_ctl` y `createdb` en la ruta de búsqueda. Deje libres los puertos 65389–65393. Ejecute los comandos desde la raíz como usuario normal. Elija un nombre nuevo para el directorio de resultados.

```bash
pnpm install --frozen-lockfile
pnpm turbo run build --filter=@mdhaps/theme-default
python -m pip install -r tests/load/requirements.txt
python tests/load/scale_run.py --profile full --output measurements
python tests/load/scale_gate.py measurements/full.json
```

El entorno temporal contiene 100 000 contenidos y 820 000 versiones en diez idiomas. Primero trabajan 32 editores y luego 64. Cada grupo realiza tres pruebas de 30 minutos con lecturas del sitio, envío de formularios y auditoría SEO en segundo plano. Use `--profile quick` para el diagnóstico. El p95 combinado anterior no se puede comparar directamente con los valores de cada operación.

En cada prueba con 32 editores, los límites de p95 son 1 s para la lista, 1,5 s para guardar y 3 s para publicar. Con 64 editores se miden la latencia y el crecimiento de la cola. Ambos grupos exigen menos del 0,1 % de errores, conservar todos los cambios y solicitudes confirmados, un informe SEO actualizado y la cola vacía al terminar.

## Proceso independiente para la cola

Por defecto, la API procesa las tareas de búsqueda y caché del tema. Para separarlas, ejecute primero desde `core/api` el comando `python -m scripts.sync_worker` con `SYNC_EXTERNAL_WORKER=true`, la misma base y los canales configurados. Luego active la opción en todas las instancias de la API y reinícielas. El SEO sigue en la API. Para volver, desactive la opción y reinicie la API antes de detener el proceso independiente.

El entorno detiene el proceso de caché durante 30 segundos a mitad de cada prueba. Mida la antigüedad de la tarea más antigua y el tiempo desde el reinicio hasta que se procesen las tareas acumuladas. La búsqueda y el análisis están desactivados. Antes de cada piloto acuerde el plazo de recuperación (RTO) y la pérdida de datos admisible (RPO).

## Resultados del ensayo de la versión 1.9

El equipo con Windows Server 2022 tenía 36 procesadores lógicos y 63,8 GiB de RAM. Se usaron PostgreSQL 17.6, Redis 7, Node.js 24.24.0, dos procesos de API para edición y uno para lectura y SEO. La tabla muestra el peor p95 de cada operación entre las tres pruebas, el máximo de la cola y la recuperación más lenta.

| Editores | Lista, ms | Guardado, ms | Publicación, ms | Formulario, ms | HTML, ms | Cola | Recuperación, s |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 32 | 190,52 | 147,61 | 172,23 | 981,48 | 5209,05 | 219 | 9,375 |
| 64 | 280,32 | 239,98 | 248,72 | 1047,34 | 5532,20 | 444 | 13,149 |

No hubo errores en 236 280 operaciones. Se verificaron 97 233 cambios y 1 081 solicitudes sin pérdidas ni duplicados. Un único cliente cargó HTML de forma secuencial sin los recursos del navegador. La selección de artículos vecinos y relacionados necesita optimización. Estas medidas no determinan la capacidad máxima.

## Revisión antes del lanzamiento

En la beta 2.0 abra `/launch` como administrador en una copia aislada. Revise la última importación de WordPress no cancelada por origen y tipo, medios, enlaces, traducciones, versiones de formularios, entregas, aprobaciones, tema, complementos, cola y controles manuales. Corrija en la sección indicada y repita la revisión. Pruebe las redirecciones, envíe cada versión activa de formulario, confirme la recepción, verifique los permisos del cliente y restaure una copia.

Solo un superadministrador puede confirmar controles manuales, registrar excepciones a las advertencias autorizadas por el propietario o revocar decisiones. Guarde las pruebas aparte e introduzca una referencia como `QA-123`. Corrija los bloqueos. Revise las decisiones tras realizar cambios. El registro recoge la declaración del operador sin comprobar por sí mismo el consentimiento.

Descargue el informe HTML para el cliente. Incluye fecha, versión, estados y cantidades sin enlaces internos, datos de solicitudes, registros ni referencias. Revíselo antes de compartirlo. El lanzamiento, la publicación y el cambio de dominio son acciones independientes.

## Cuándo repetir las comprobaciones de lanzamiento

Tras cambiar el destinatario, envía una prueba desde cada versión afectada del formulario y confirma su recepción. Un canal desconectado bloquea la comprobación. Si cambia la dirección de una página de WordPress o el tema, prueba de nuevo las redirecciones en el navegador. Si cambian los roles o las asignaciones, revisa el acceso como cliente. Si al confirmar en `/launch` recibes `409`, actualiza el informe y revisa los puntos afectados.

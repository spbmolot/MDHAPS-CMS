# Analítica y recomendaciones editoriales

## Conecta ClickHouse

La recopilación está desactivada mientras `CLICKHOUSE_HOST` esté vacío. Para una API local en el host y ClickHouse en Docker, antes de crear el contenedor define una contraseña exclusiva en la variable de entorno `CLICKHOUSE_PASSWORD` del proceso de Compose. ClickHouse la requiere al arrancar. Redis y Meilisearch pueden iniciarse sin ella. Pasa el secreto por el entorno o un archivo `.env` en la raíz fuera del control de versiones. Inicia el servicio desde la raíz del proyecto.

```sh
docker compose up -d clickhouse
docker compose ps clickhouse
curl http://127.0.0.1:8123/ping
```

Añade estos ajustes en `core/api/.env`. Sustituye la contraseña de ejemplo por la que pasaste al contenedor. La aplicación y Compose leen archivos de configuración distintos. Asigna una base de datos y una cuenta a cada sitio aislado. Reinicia la API.

```dotenv
CLICKHOUSE_HOST=127.0.0.1
CLICKHOUSE_PORT=8123
CLICKHOUSE_USER=mdhaps
CLICKHOUSE_PASSWORD=replace-with-the-same-secret
CLICKHOUSE_DATABASE=mdhaps_analytics
ANALYTICS_RETENTION_DAYS=365
ANALYTICS_FLUSH_SECONDS=5
```

La cuenta necesita permisos para crear la base de datos y las tablas, alterar el esquema, escribir y leer. Al conectar, la API prepara `page_views`, `search_queries` y `form_events`. Si la API está en otra red, configura un host accesible desde su proceso. Restringe el acceso directo a ClickHouse.

## Verifica la recopilación de eventos

1. Abre un artículo publicado en un navegador normal. Busca `POST /api/analytics/collect` y HTTP 204 en el panel de red. Los eventos llegan a la base de datos por lotes. Una respuesta 204 por sí sola no confirma que se guardara una fila.
2. Inicia sesión con `analytics:read` y abre Analítica pasado el intervalo de escritura. Comprueba la ruta, el idioma y la hora en el resumen y los últimos 30 minutos de actividad.
3. Haz una [búsqueda](search.md) pública de una frase que sepas que falta. Solo cuenta la primera página de resultados. Se excluyen las búsquedas con acceso a borradores. Para verificar el embudo, abre un [formulario](forms.md) publicado, sitúa el cursor en un campo y envía una solicitud de prueba.

## Usa las recomendaciones

El resumen incluye hoy. Las recomendaciones comparan días UTC completos con el periodo anterior de igual duración. Abre una sugerencia y revisa los datos en que se basa antes de modificar el contenido. El servidor aplica reglas sin consultar un modelo de lenguaje. Muestra como máximo una recomendación por sección y nunca publica cambios automáticamente.

| Indicador                                                              | Qué comprobar                                                                                                                        |
| ---------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| Al menos dos envíos atribuidos a una ruta interna conocida             | Identifica la última página antes de abrir el formulario. Compara la tasa y el volumen de envíos. Comprueba las ventas por separado. |
| Caída mínima del 25% desde una base de 10 visitas o más                | Comprueba disponibilidad, cambios de URL, estacionalidad y cobertura de la recopilación en ambos periodos.                           |
| Al menos tres búsquedas sin resultados                                 | Revisa el idioma y el estado del índice. Considera añadir al contenido los términos del lector.                                      |
| Al menos cinco visitas a una versión lingüística pendiente de revisión | Abre el [centro de traducción](translations.md) y busca texto ausente o modificado.                                                  |
| Al menos diez visitas y 90 días sin cambios                            | Revisa fechas, precios, datos de contacto y enlaces del artículo.                                                                    |
| El mismo campo fue el último en al menos tres intentos incompletos     | Comprueba la etiqueta, la obligatoriedad y la entrada en móviles. El último campo enfocado no explica el motivo del abandono.        |

Emitir un token cuenta como abrir un formulario. El primer campo enfocado o el envío marcan el inicio. Cada intento tiene un plazo de 30 minutos. Los envíos eliminados o marcados como spam posteriormente permanecen en las estadísticas de eventos. Las cifras pueden diferir de la bandeja de entrada actual.

Las recomendaciones de contenido exigen `content:read`. Las traducciones requieren además `translations:read` y `versions:read`. El constructor requiere `forms:manage`. La comparación con el catálogo abarca hasta 500 rutas populares y 500 pares de ruta e idioma. Para URL personalizadas, consulta las reglas de `core/api/app/services/insights.py`.

## Leer el informe de formularios

Compare las aperturas, los inicios de cumplimentación, los envíos y los abandonos por formulario, versión e idioma. Tras 30 minutos, una apertura sin envío cuenta como abandono aunque el visitante no haya seleccionado ningún campo. La fecha de apertura en UTC determina el periodo del informe. Repetir un evento no aumenta los contadores.

El informe muestra hasta 30 combinaciones ordenadas por aperturas. Señala las listas recortadas, la ausencia de eventos, los idiomas desconocidos y los archivos antiguos que agrupan idiomas. Los intentos sin apertura registrada se cuentan por separado. Un guion sustituye la tasa de conversión de los grupos con intentos en curso o datos incompletos. Evalúe la conversión con solicitudes de visitantes reales.

La recomendación semanal abre la traducción correspondiente o el formulario actual en el idioma del visitante. El editor selecciona el campo si sigue existiendo y avisa si ha cambiado la versión. Los grupos incompletos no generan recomendaciones sobre campos.

## Informe semanal y API

Abre la pestaña Informe semanal en `/analytics?tab=weekly`. En instalaciones bajo `/admin` añade ese prefijo. Selecciona una semana y usa la opción de imprimir para guardar un PDF. Desde el lunes a las 01:00 UTC la API archiva la semana anterior de lunes a domingo. Tras un fallo temporal reintenta a los cinco minutos. La instantánea se guarda en la base principal del sitio. Los eventos tardíos no modifican los informes archivados.

Hay hasta 12 semanas completas disponibles dentro del periodo de retención. Sin instantánea se usan los eventos restantes y el catálogo actual. La interfaz indica estos recálculos. Comparar dos periodos de 30 días requiere al menos 61 días contando hoy. La cobertura real puede ser menor si la recopilación empezó hace poco.

Las consultas de lectura requieren autenticación. A continuación se muestran rutas de ejemplo. Consulta la [referencia de rutas](routes.md) para ver el inventario de la API.

```http
GET /api/analytics/summary?days=7
GET /api/analytics/realtime?minutes=30
GET /api/analytics/insights?days=7
GET /api/analytics/weekly?weeks_ago=0
```

## Eventos ausentes y privacidad

- Si la API devuelve `{"enabled": false}`, revisa la configuración del proceso activo. Ante un 503 comprueba puerto, contraseña, permisos y registros de la API. Los intentos de conexión se separan al menos 30 segundos. Durante una interrupción usa informes semanales archivados.
- Cada búfer en memoria admite hasta 50 000 eventos. Si se llena, se descartan los más antiguos. Reiniciar puede perder eventos pendientes. Comprueba la continuidad de la recopilación antes de concluir que bajó el tráfico.
- El identificador del visitante cambia cada día según UTC. Una persona puede contar varios días y un proxy compartido puede agrupar visitantes. Se respetan las señales DNT y GPC. Los eventos de campo omiten las respuestas. Los términos de búsqueda y los títulos pueden contener información personal. Limita el acceso a ellos y a las copias de seguridad.

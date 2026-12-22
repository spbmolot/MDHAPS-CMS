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

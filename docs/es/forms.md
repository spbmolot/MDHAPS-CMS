# Formularios, clientes potenciales y entrega

## Crea un formulario de consulta

1. Con el permiso `forms:manage` abre `/forms`. En Studio publica al menos un servicio y un especialista. Elige la plantilla de consulta y conserva `consultation` para los enlaces automáticos. Si el sitio no tiene catálogo, usa la plantilla de sugerencias. La dirección queda fija al guardar.
2. Ordena los campos arrastrándolos o con las flechas. Haz que el teléfono dependa de un selector de contacto situado encima. Si se elige correo electrónico, solo debe aparecer ese campo. Actualiza las reglas dependientes antes de eliminar una opción. Revisa las etiquetas, los campos obligatorios y el texto de consentimiento en cada idioma de destino.
3. Prueba todas las opciones en Vista previa. No se registra ninguna visita ni se crea un cliente potencial. Activa la recepción de envíos y guarda. Abre el formulario en el sitio público y haz un envío real de prueba con datos ficticios. Comprueba que no incluya respuestas ocultas.

Lea la advertencia del editor antes de retirar el último servicio o especialista. Si una lista obligatoria se queda sin opciones, se mostrará una explicación. Publique un formulario `contact` independiente de esas listas para ofrecer otra vía de contacto. Recargue la página después de volver a publicar las entradas.

Studio muestra el plazo del servicio elegido. Si cambia entre la página del servicio y el formulario, el visitante verá ambos plazos. La solicitud conserva las condiciones mostradas y los números de versión del servicio elegido. Los clientes propios deben enviar el valor firmado `offer.token` de la opción seleccionada en `offers.<key>.current` y, si existe, `offer.previous.token` en `offers.<key>.previous`. Sustituya `<key>` por la clave del campo. Vuelva a solicitar el formulario después de 24 horas.

Para mostrar un enlace, utilice `link_service=` sin valor o `link_service=house` para un solo servicio. Omita el parámetro al mostrar el formulario completo. Los temas anteriores sin `offers` pueden seguir enviando solicitudes, pero en ellas no se guardan las condiciones.

## Adjuntos y permisos

Un formulario admite hasta dos campos de archivo, cada uno con un PDF, JPEG o PNG de hasta 5 MiB. El límite por imagen es de 25 megapíxeles. Los archivos se guardan con los datos del sitio y se descargan por la ruta protegida del cliente potencial. La validación no incluye análisis antivirus. Restringe el acceso a las copias de seguridad y define una política de eliminación.

El personal con `leads:manage` puede filtrar envíos, descargar adjuntos, actualizar el estado, añadir notas, reintentar la entrega y eliminar clientes potenciales. Cada registro conserva las etiquetas enviadas, los campos visibles, el idioma y los detalles del consentimiento aunque luego cambie el formulario.

## Conecta un canal

| Canal              | Configuración del servidor                                                                                                               |
| ------------------ | ---------------------------------------------------------------------------------------------------------------------------------------- |
| Correo electrónico | `FORM_SMTP_HOST`, `FORM_SMTP_PORT`, `FORM_SMTP_SECURITY`, `FORM_SMTP_USERNAME`, `FORM_SMTP_PASSWORD`, `FORM_EMAIL_FROM`, `FORM_EMAIL_TO` |
| Telegram           | `FORM_TELEGRAM_BOT_TOKEN`, `FORM_TELEGRAM_CHAT_ID`                                                                                       |
| CRM                | `FORM_CRM_URL`, `FORM_CRM_TOKEN`                                                                                                         |

Configura `FORM_ADMIN_URL` y solo los canales previstos en el servidor. Reinicia la API y prueba con un destinatario de prueba autorizado. Consulta el historial de entrega antes de reintentar. Si el CRM confirmó una solicitud y se perdió su respuesta, coteja primero el identificador del cliente potencial. Compara visitas, avance por campos y envíos completos en [Analítica](analytics.md).

## Catálogo y confirmación

Cada consulta devuelve hasta 50 opciones. La búsqueda usa el título publicado en el idioma del visitante o el slug. Sustituye `version` por la versión del formulario. Para buscar especialistas usa `kind=specialist`. Pasa `next_cursor` sin cambios como `cursor` y empieza de nuevo si cambia la consulta.

```http
GET /api/public/forms/consultation/options?locale=fr&kind=service&version=1&q=maison
```

Envía `catalog_version=2` y los valores firmados de cada servicio y especialista elegido. Si recibes `409 offer_changed`, muestra ambas versiones de `detail.option.offer`. Envía las dos firmas y `offers.<key>.confirmed=true` solo cuando el visitante acepte. Sin comparación, vuelve a cargar el formulario. Si el plazo pasa de 12 a 16 semanas tras el envío, la solicitud conserva las 12 semanas.

## Enviar las condiciones al CRM

Por defecto `v1` envía las respuestas sin adjuntos. Con `v2` indica las claves exactas de los campos. El evento `lead.created` conserva `id`, `locale` y `form_version`. Solo aparecen las respuestas permitidas en `values` y los nombres, plazos y versiones aceptados en `offers`. Una lista vacía excluye ambos contenidos. Se omiten archivos, firmas, condiciones anteriores y notas internas.

```dotenv
FORM_CRM_EVENT_VERSION=v2
FORM_CRM_FIELDS=service,specialist,email
FORM_CRM_IDEMPOTENT=false
```

El receptor HTTPS debe guardar en una misma transacción la solicitud y su clave única `Idempotency-Key`, igual a `id`. Al repetirse la entrega, confirma el éxito sin crear otra fila. Activa `FORM_CRM_IDEMPOTENT=true` solo tras probar la pérdida de la respuesta.

Por defecto, un resultado incierto detiene el envío en `reconcile`. Busca en el CRM el ID de la ficha. Confirma la recepción si existe. Autoriza el reenvío solo si has verificado que falta. Si tienes dudas, deja la revisión pendiente. Cambiar la dirección o la configuración puede impedir el reenvío.

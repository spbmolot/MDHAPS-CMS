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

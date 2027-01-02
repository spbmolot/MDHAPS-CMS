# API e integraciones

## Lee la primera página

Inicia la API y publica una entrada desde el panel de administración. Estos ejemplos de terminal usan Bash, curl y el puerto de desarrollo local. En un sitio desplegado usa el origen HTTPS público. Consulta los verbos, rutas y parámetros de consulta en la [referencia HTTP](routes.md). En desarrollo abre `/docs` para ver los modelos de solicitud y respuesta.

```bash
API=http://127.0.0.1:8020/api
curl -fsS "$API/health/ready"
curl -fsS "$API/content/post?page=1&limit=10"
```

Lee `items` y avanza con `page` hasta `pages`. Usa el `slug` del elemento para `GET /api/content/{content_type}/{slug}`. El tipo de contenido determina la estructura de `fields`. Las consultas públicas devuelven contenido publicado. Una lista vacía puede indicar que solo hay borradores. Para obtener una lista localizada, pasa `locale=ru` tras activar ese idioma.

En la respuesta de `GET /api/content/{content_type}/{slug}`, `published_locales` enumera los idiomas activos con traducciones publicadas. No se base en este campo para los borradores. Para `hreflang`, incluya el idioma principal y compruebe que cada página está disponible.

Para `post` y `page`, añade `?include_translation=ru` a la URL del elemento para obtener el original y una traducción en la misma solicitud. El objeto `published_translation` contiene `fields` y `meta` solo para una traducción publicada en un idioma activo. Se conservan los campos originales. El objeto se omite si la traducción no existe, sigue sin publicarse o se usa `draft_token`.

## Elige las credenciales

- Para un servicio, un administrador con `api_keys:manage` crea una clave en Configuración → Claves de API. Copia el secreto una sola vez al almacén de secretos del servidor, fija la caducidad y concede solo los [permisos](roles.md) necesarios. Envía `X-API-Key` o `Authorization: Bearer`. Una clave de máquina no puede gestionar usuarios ni emitir más claves.
- Para integrar a un usuario, envía el correo y la contraseña en JSON a `POST /api/auth/login` por HTTPS. Envía el token de acceso como Bearer. Al caducar, usa `POST /api/auth/refresh` con `refresh_token` una sola vez, reemplaza ambos tokens juntos y ejecuta en serie las renovaciones simultáneas. Cierra la sesión con `POST /api/auth/logout`.
- El panel de administración usa `apiFetch` de `core/admin/lib/api.ts`, cookies de sesión, Redis y `X-MDHAPS-Session`. Define `ADMIN_ORIGINS` según la [configuración](configuration.md). Nunca incrustes claves de servicio en código del navegador ni variables de entorno públicas.

## Guardar las preferencias del perfil

Consulte `profile_key` y las preferencias actuales con `GET /api/auth/session/appearance`. Para `PATCH /api/auth/session/appearance` siguen siendo obligatorios la clave, una sesión de navegador válida, un origen autorizado y la cabecera `X-MDHAPS-Session: 1`. Si se cambia de cuenta, la API devuelve `409`.

Las solicitudes habituales conservan su formato. Para una actualización condicional, añada el objeto `expected` con los valores anteriores de los campos que modifica, sin añadir ni omitir ninguno (`accent_color`, `theme`, `locale`). Cada preferencia admite `null`. Si solo cambia el tema de `light` a `dark`, asigne a `expected` el valor `{"theme":"light"}`.

La API comprueba y guarda los valores en una operación atómica. Si alguno no coincide, devuelve `412` y deja todos los campos intactos. Para admitir reintentos condicionales, actualice primero la API y después las interfaces.

## Escribe un borrador sin sobrescribir cambios

Usa un sitio de prueba con el esquema estándar `post`. Carga una clave con `content:read` y `content:write` en `MDHAPS_API_KEY`. Elige una dirección única. Ejecuta la solicitud de creación una sola vez.

```bash
curl -fsS "$API/content/post" \
  -H "X-API-Key: $MDHAPS_API_KEY" -H "Content-Type: application/json" \
  -d '{"slug":"integration-demo","status":"draft","fields":{"title":"First draft","body":"<p>Hello</p>"}}'
curl -fsS "$API/content/post/integration-demo" -H "X-API-Key: $MDHAPS_API_KEY"
```

1. Lee `version`. Úsalo como `expected_version` en el cuerpo JSON de `PUT /api/content/post/integration-demo`. Sustituye la versión de ejemplo por el valor leído.

```json
{ "expected_version": 1, "fields": { "title": "Revised draft" } }
```

2. Ante `409`, conserva los cambios locales, recupera el contenido actual y resuelve el conflicto antes de reenviar. Ante `422`, revisa los campos obligatorios, las restricciones del esquema y la validación de plugins. Ante `401` o `403`, verifica las credenciales y los permisos.
3. Publicar requiere `content:publish`. Para `POST /api/content/post/integration-demo/publish` pasa `expected_version` en la cadena de consulta. Si se exigen aprobaciones, usa el flujo editorial del panel de administración. Comprueba el resultado público sin credenciales.

## GraphQL y TypeScript

El esquema GraphQL de solo lectura sigue los tipos de contenido activos. Usa el campo singular con `slug` para un registro o `postList` para una colección. Revisa el array `errors` incluso con HTTP 200. La escritura usa REST. La introspección está desactivada en producción.

```bash
curl -fsS "$API/graphql" -H "Content-Type: application/json" \
  -d '{"query":"{ postList(page: 1, limit: 10, sort: \"slug\") { total pages items { slug status } } }"}'
```

En un proyecto TypeScript del espacio de trabajo con `@mdhaps/sdk`, la URL base incluye `/api`. Crea un cliente por sesión de usuario para aislar las credenciales.

```ts
import { createClient } from '@mdhaps/sdk';

const client = createClient({ apiUrl: 'http://127.0.0.1:8020/api' });
const page = await client.getContent('post', { page: 1, limit: 10 });
console.log(page.items.map((post) => post.slug));
```

Genera los tipos de campo desde la raíz tras definir `MDHAPS_API_KEY` con `content_types:read`. Regenéralos si cambia el esquema o los plugins y comprueba los tipos de la aplicación que los usa.

```bash
pnpm --filter @mdhaps/codegen build
node packages/codegen/dist/index.js --api-url "$API" --out mdhaps-types.d.ts
```

## Verifica y procesa webhooks

1. Registra un receptor HTTPS, elige eventos de `GET /api/webhooks/events` como `content.published` y guarda el secreto de suscripción en privado. Usa `POST /api/webhooks/{webhook_id}/test` antes de activar acciones de negocio.
2. Verifica `X-Webhook-Signature` con el JSON analizado y serializado con las claves ordenadas y el formato predeterminado de Python. El emisor firma esa representación. Reproduce exactamente el código de `core/api/app/core/webhooks.py`, incluidos escapes y espacios. Rechaza firmas ausentes o inválidas.

```python
import hashlib
import hmac
import json

def valid(body: bytes, secret: str, signature: str) -> bool:
    payload = json.dumps(json.loads(body), sort_keys=True).encode("utf-8")
    expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, expected)
```

3. Elimina duplicados por suscripción y `X-Webhook-Event-ID`, guarda el evento antes de responder `2xx` y procesa las operaciones lentas de forma asíncrona. Comprueba los intentos de entrega en `GET /api/webhooks/{webhook_id}/deliveries`. Asegura que los reintentos sean seguros si el evento llega dos veces.

Una sección del campo `blocks` puede incluir un `_block_id` de 32 caracteres hexadecimales en minúscula. Consérvalo al editar, mover, exportar e importar. Usa el mismo identificador para la traducción vinculada. Asigna uno nuevo a cada copia. No puede repetirse en un mismo registro o traducción.

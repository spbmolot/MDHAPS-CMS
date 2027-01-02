# API and integrations

## Read the first page

Run the API and publish a post in the admin panel. These terminal examples use Bash, curl and the local development port. On a deployed site use the public HTTPS origin. Find verbs, paths and query parameters in the [HTTP reference](routes.md). Open `/docs` in development for request and response models.

```bash
API=http://127.0.0.1:8020/api
curl -fsS "$API/health/ready"
curl -fsS "$API/content/post?page=1&limit=10"
```

Read `items` and follow `page` through `pages`. Use the item’s `slug` for `GET /api/content/{content_type}/{slug}`. The content type determines the structure of `fields`. Public reads return published material. An empty list can mean that only drafts exist. For a localized listing pass `locale=ru` after enabling that language.

On `GET /api/content/{content_type}/{slug}`, `published_locales` lists the active languages with published translations. Do not rely on this field for draft previews. For `hreflang`, include the primary language and verify each page is available.

For `post` and `page`, add `?include_translation=ru` to the item URL to get the original and one translation in a single request. The `published_translation` object contains `fields` and `meta` only for a published translation in an active language. The original fields stay intact. The object is absent for missing or unpublished translations and requests with `draft_token`.

## Choose credentials

- For a service, an administrator with `api_keys:manage` creates a key in Settings → API Keys. Copy the secret once to a server secret store, set an expiry and grant only the [permissions](roles.md) required. Pass `X-API-Key` or `Authorization: Bearer`. A machine key cannot manage users or issue more keys.
- For a user integration, send the email and password as JSON to `POST /api/auth/login` over HTTPS. Send the access token as a Bearer token. On expiry use `POST /api/auth/refresh` with `refresh_token` once, replace both tokens together and serialize concurrent refreshes. End the session with `POST /api/auth/logout`.
- The admin panel uses `apiFetch` from `core/admin/lib/api.ts`, session cookies, Redis and `X-MDHAPS-Session`. Configure `ADMIN_ORIGINS` as described in [configuration](configuration.md). Never embed service keys in browser code or public environment variables.

## Save profile preferences

Read `profile_key` and the current preferences with `GET /api/auth/session/appearance`. For `PATCH /api/auth/session/appearance`, the key, a valid browser session, a trusted origin and the `X-MDHAPS-Session: 1` header remain mandatory. If the account has changed, the API returns `409`.

Ordinary requests keep their existing format. For a conditional update, add an `expected` object with the previous values of exactly the fields being changed (`accent_color`, `theme`, `locale`). Each preference can be `null`. When changing only the theme from `light` to `dark`, set `expected` to `{"theme":"light"}`.

The API checks and writes the values atomically. Any mismatch returns `412` and leaves every field unchanged. Upgrade the API before the interfaces to support conditional retries.

## Write a draft without overwriting edits

Use a test site with the standard `post` schema. Load a key with `content:read` and `content:write` into `MDHAPS_API_KEY`. Choose a unique address. Run the creation request once.

```bash
curl -fsS "$API/content/post" \
  -H "X-API-Key: $MDHAPS_API_KEY" -H "Content-Type: application/json" \
  -d '{"slug":"integration-demo","status":"draft","fields":{"title":"First draft","body":"<p>Hello</p>"}}'
curl -fsS "$API/content/post/integration-demo" -H "X-API-Key: $MDHAPS_API_KEY"
```

1. Read `version`. Use it as `expected_version` in the JSON body of `PUT /api/content/post/integration-demo`. Replace the example version below with the value you read.

```json
{ "expected_version": 1, "fields": { "title": "Revised draft" } }
```

2. On `409`, keep local edits, fetch the latest content and resolve the conflict before resubmitting. On `422`, check required fields, schema constraints and plugin validation. On `401` or `403`, check credential validity and permissions.
3. Publishing requires `content:publish`. For `POST /api/content/post/integration-demo/publish` pass `expected_version` in the query string. If approvals are required, use the editorial workflow in the admin panel. Verify the public result without credentials.

## GraphQL and TypeScript

The read-only GraphQL schema follows active content types. Use the singular field with `slug` for a single record or `postList` for a collection. Check the `errors` array even on HTTP 200. Writes use REST. Introspection is disabled in production.

```bash
curl -fsS "$API/graphql" -H "Content-Type: application/json" \
  -d '{"query":"{ postList(page: 1, limit: 10, sort: \"slug\") { total pages items { slug status } } }"}'
```

In a workspace TypeScript project using `@mdhaps/sdk`, the base URL includes `/api`. Create a separate client per user session to isolate credentials.

```ts
import { createClient } from '@mdhaps/sdk';

const client = createClient({ apiUrl: 'http://127.0.0.1:8020/api' });
const page = await client.getContent('post', { page: 1, limit: 10 });
console.log(page.items.map((post) => post.slug));
```

Generate field types from the root after setting `MDHAPS_API_KEY` with `content_types:read`. Regenerate after schema or plugin changes and run the consuming application’s type check.

```bash
pnpm --filter @mdhaps/codegen build
node packages/codegen/dist/index.js --api-url "$API" --out mdhaps-types.d.ts
```

## Verify and process webhooks

1. Register an HTTPS receiver, choose events from `GET /api/webhooks/events` such as `content.published` and store the subscription secret privately. Use `POST /api/webhooks/{webhook_id}/test` before enabling business actions.
2. Verify `X-Webhook-Signature` against the parsed JSON serialized with Python’s sorted keys and default formatting. The sender signs that representation. Reproduce the code in `core/api/app/core/webhooks.py` exactly, including escaping and spaces. Reject a missing or invalid signature.

```python
import hashlib
import hmac
import json

def valid(body: bytes, secret: str, signature: str) -> bool:
    payload = json.dumps(json.loads(body), sort_keys=True).encode("utf-8")
    expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, expected)
```

3. Deduplicate by subscription and `X-Webhook-Event-ID`, persist the event before returning a `2xx` response and process slow operations asynchronously. Check delivery attempts under `GET /api/webhooks/{webhook_id}/deliveries`. Keep retries safe if the same event arrives twice.

A section in a `blocks` field can carry a `_block_id` of 32 lowercase hexadecimal characters. Preserve it on edits, moves, export and import. Pass the same ID for a linked translation. Assign unique IDs to new copies. IDs must not repeat within a record or an individual translation.

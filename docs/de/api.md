# API und Integrationen

## Erste Seite lesen

Starten Sie die API und veröffentlichen Sie im Adminbereich einen Beitrag. Die Terminalbeispiele nutzen Bash, curl und den lokalen Entwicklungsport. Verwenden Sie im Betrieb die öffentliche HTTPS-Origin. Methoden, Pfade und Abfrageparameter finden Sie in der [HTTP-Referenz](routes.md). Öffnen Sie in der Entwicklung `/docs` für Anfrage- und Antwortmodelle.

```bash
API=http://127.0.0.1:8020/api
curl -fsS "$API/health/ready"
curl -fsS "$API/content/post?page=1&limit=10"
```

Lesen Sie `items` und durchlaufen Sie `page` bis `pages`. Nutzen Sie den `slug` des Eintrags für `GET /api/content/{content_type}/{slug}`. Der Inhaltstyp bestimmt die Struktur von `fields`. Öffentliche Lesezugriffe liefern veröffentlichte Inhalte. Eine leere Liste kann bedeuten, dass nur Entwürfe existieren. Für eine lokalisierte Liste übergeben Sie nach Aktivierung der Sprache `locale=ru`.

In der Antwort auf `GET /api/content/{content_type}/{slug}` enthält `published_locales` die aktiven Sprachen mit veröffentlichten Übersetzungen. Verlassen Sie sich bei Entwürfen nicht auf dieses Feld. Ergänzen Sie für `hreflang` die Hauptsprache und prüfen Sie die Erreichbarkeit jeder Seite.

Bei `post` und `page` können Sie mit `?include_translation=ru` an der Adresse des Eintrags das Original und eine Übersetzung zusammen abrufen. Das Objekt `published_translation` enthält `fields` und `meta` nur für eine veröffentlichte Übersetzung in einer aktiven Sprache. Die Originalfelder bleiben erhalten. Bei fehlender oder unveröffentlichter Übersetzung sowie bei Anfragen mit `draft_token` fehlt das Objekt.

## Zugangsdaten wählen

- Für einen Dienst erstellt ein Administrator mit `api_keys:manage` unter Einstellungen → API-Schlüssel einen Schlüssel. Kopieren Sie das Geheimnis einmal in einen serverseitigen Geheimnisspeicher, setzen Sie ein Ablaufdatum und gewähren Sie nur erforderliche [Berechtigungen](roles.md). Übergeben Sie `X-API-Key` oder `Authorization: Bearer`. Maschinenschlüssel können weder Benutzer verwalten noch weitere Schlüssel ausstellen.
- Für eine Benutzerintegration senden Sie E-Mail und Passwort als JSON per HTTPS an `POST /api/auth/login`. Senden Sie das Zugriffstoken als Bearer-Token. Verwenden Sie nach Ablauf einmalig `POST /api/auth/refresh` mit `refresh_token`, ersetzen Sie beide Tokens gemeinsam und führen Sie gleichzeitige Aktualisierungen nacheinander aus. Beenden Sie die Sitzung mit `POST /api/auth/logout`.
- Der Adminbereich nutzt `apiFetch` aus `core/admin/lib/api.ts`, Sitzungscookies, Redis und `X-MDHAPS-Session`. Richten Sie `ADMIN_ORIGINS` gemäß [Konfiguration](configuration.md) ein. Hinterlegen Sie Dienstschlüssel nie im Browsercode oder in öffentlichen Umgebungsvariablen.

## Profileinstellungen speichern

Lesen Sie `profile_key` und die aktuellen Einstellungen mit `GET /api/auth/session/appearance` aus. Für `PATCH /api/auth/session/appearance` sind dieser Schlüssel, eine gültige Browsersitzung, ein zugelassener Ursprung und der Header `X-MDHAPS-Session: 1` weiterhin erforderlich. Bei einem Kontowechsel antwortet die API mit `409`.

Das bisherige Anfrageformat bleibt gültig. Für eine bedingte Änderung ergänzen Sie das Objekt `expected` mit den bisherigen Werten genau der Felder, die Sie ändern (`accent_color`, `theme`, `locale`). Jede Einstellung kann den Wert `null` haben. Wechseln Sie nur das Farbschema von `light` auf `dark`, setzen Sie `expected` auf `{"theme":"light"}`.

Die API prüft und speichert die Werte atomar. Bei einer Abweichung gibt sie `412` zurück und ändert kein Feld. Aktualisieren Sie zuerst die API und dann die Oberflächen, damit bedingte Wiederholungen funktionieren.

## Entwurf ohne Überschreiben fremder Änderungen speichern

Nutzen Sie eine Testwebsite mit Standardschema `post`. Laden Sie einen Schlüssel mit `content:read` und `content:write` in `MDHAPS_API_KEY`. Wählen Sie eine eindeutige Adresse. Führen Sie die Erstellungsanfrage einmal aus.

```bash
curl -fsS "$API/content/post" \
  -H "X-API-Key: $MDHAPS_API_KEY" -H "Content-Type: application/json" \
  -d '{"slug":"integration-demo","status":"draft","fields":{"title":"First draft","body":"<p>Hello</p>"}}'
curl -fsS "$API/content/post/integration-demo" -H "X-API-Key: $MDHAPS_API_KEY"
```

1. Lesen Sie `version`. Verwenden Sie den Wert als `expected_version` im JSON-Body von `PUT /api/content/post/integration-demo`. Ersetzen Sie die folgende Beispielversion durch den gelesenen Wert.

```json
{ "expected_version": 1, "fields": { "title": "Revised draft" } }
```

2. Behalten Sie bei `409` lokale Änderungen, laden Sie die neuesten Inhalte und lösen Sie vor erneutem Absenden den Konflikt. Prüfen Sie bei `422` Pflichtfelder, Schemavorgaben und Plugin-Validierung. Prüfen Sie bei `401` oder `403` Gültigkeit der Zugangsdaten und Rechte.
3. Die Veröffentlichung erfordert `content:publish`. Übergeben Sie bei `POST /api/content/post/integration-demo/publish` den Wert `expected_version` in der Abfragezeichenfolge. Bei Freigabepflicht nutzen Sie den Redaktionsablauf im Adminbereich. Prüfen Sie das öffentliche Ergebnis ohne Zugangsdaten.

## GraphQL und TypeScript

Das schreibgeschützte GraphQL-Schema folgt den aktiven Inhaltstypen. Nutzen Sie für einen Eintrag das Singularfeld mit `slug`, für eine Sammlung `postList`. Prüfen Sie das Array `errors` auch bei HTTP 200. Schreibzugriffe erfolgen per REST. Introspektion ist in Produktion deaktiviert.

```bash
curl -fsS "$API/graphql" -H "Content-Type: application/json" \
  -d '{"query":"{ postList(page: 1, limit: 10, sort: \"slug\") { total pages items { slug status } } }"}'
```

In TypeScript-Projekten im Workspace mit `@mdhaps/sdk` enthält die Basis-URL `/api`. Erstellen Sie für jede Benutzersitzung einen eigenen Client, um Zugangsdaten zu trennen.

```ts
import { createClient } from '@mdhaps/sdk';

const client = createClient({ apiUrl: 'http://127.0.0.1:8020/api' });
const page = await client.getContent('post', { page: 1, limit: 10 });
console.log(page.items.map((post) => post.slug));
```

Setzen Sie `MDHAPS_API_KEY` mit `content_types:read` und generieren Sie Feldtypen im Projektstamm. Wiederholen Sie die Generierung nach Schema- oder Plugin-Änderungen und führen Sie die Typprüfung der nutzenden Anwendung aus.

```bash
pnpm --filter @mdhaps/codegen build
node packages/codegen/dist/index.js --api-url "$API" --out mdhaps-types.d.ts
```

## Webhooks prüfen und verarbeiten

1. Registrieren Sie einen HTTPS-Empfänger, wählen Sie Ereignisse aus `GET /api/webhooks/events` wie `content.published` und speichern Sie das Abonnementgeheimnis vertraulich. Testen Sie mit `POST /api/webhooks/{webhook_id}/test`, bevor Sie Geschäftsaktionen aktivieren.
2. Prüfen Sie `X-Webhook-Signature` anhand des eingelesenen JSON, das Sie mit sortierten Schlüsseln und Python-Standardformatierung serialisieren. Der Absender signiert diese Darstellung. Übernehmen Sie den Code aus `core/api/app/core/webhooks.py` exakt, einschließlich Maskierung und Leerzeichen. Weisen Sie fehlende oder ungültige Signaturen zurück.

```python
import hashlib
import hmac
import json

def valid(body: bytes, secret: str, signature: str) -> bool:
    payload = json.dumps(json.loads(body), sort_keys=True).encode("utf-8")
    expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, expected)
```

3. Erkennen Sie Duplikate anhand von Abonnement und `X-Webhook-Event-ID`. Speichern Sie das Ereignis dauerhaft vor der `2xx`-Antwort und verarbeiten Sie langsame Vorgänge asynchron. Prüfen Sie Zustellversuche unter `GET /api/webhooks/{webhook_id}/deliveries`. Stellen Sie sicher, dass bei doppeltem Ereigniseingang Wiederholungen gefahrlos sind.

Ein Abschnitt in einem Feld vom Typ `blocks` kann eine `_block_id` aus 32 hexadezimalen Zeichen mit Kleinbuchstaben enthalten. Behalten Sie sie beim Bearbeiten, Verschieben, Export und Import bei. Verknüpfte Übersetzungen verwenden dieselbe ID. Vergeben Sie für Kopien neue IDs. Innerhalb eines Eintrags oder einer Übersetzung muss jede ID eindeutig sein.

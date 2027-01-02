# API et intégrations

## Lire la première page

Lancez l’API et publiez un article dans l’administration. Ces exemples de terminal utilisent Bash, curl et le port local de développement. Sur un site déployé, utilisez l’origine HTTPS publique. Consultez les verbes, chemins et paramètres de requête dans la [référence HTTP](routes.md). En développement, ouvrez `/docs` pour les modèles de requête et de réponse.

```bash
API=http://127.0.0.1:8020/api
curl -fsS "$API/health/ready"
curl -fsS "$API/content/post?page=1&limit=10"
```

Lisez `items` et parcourez `page` jusqu’à `pages`. Utilisez le `slug` de l’élément pour `GET /api/content/{content_type}/{slug}`. Le type de contenu détermine la structure de `fields`. La lecture publique renvoie les contenus publiés. Une liste vide peut indiquer que seuls des brouillons existent. Pour une liste localisée, passez `locale=ru` après activation de cette langue.

Dans la réponse à `GET /api/content/{content_type}/{slug}`, `published_locales` indique les langues actives disposant d’une traduction publiée. Ne vous fiez pas à ce champ pour les brouillons. Pour `hreflang`, ajoutez la langue principale et vérifiez que chaque page est accessible.

Pour `post` et `page`, ajoutez `?include_translation=ru` à l’adresse du contenu pour obtenir l’original et une traduction en une seule requête. L’objet `published_translation` contient `fields` et `meta` uniquement pour une traduction publiée dans une langue active. Les champs d’origine restent intacts. L’objet est absent si la traduction manque, reste inédite ou si la requête utilise `draft_token`.

## Choisir les identifiants

- Pour un service, un administrateur disposant de `api_keys:manage` crée une clé dans Paramètres → Clés API. Copiez le secret une seule fois dans un coffre sur le serveur, fixez une expiration et accordez uniquement les [autorisations](roles.md) nécessaires. Transmettez `X-API-Key` ou `Authorization: Bearer`. Une clé machine ne peut ni gérer les utilisateurs ni émettre d’autres clés.
- Pour intégrer un utilisateur, envoyez courriel et mot de passe en JSON à `POST /api/auth/login` via HTTPS. Envoyez le jeton d’accès comme jeton Bearer. À expiration, utilisez `POST /api/auth/refresh` avec `refresh_token` une seule fois, remplacez les deux jetons ensemble et sérialisez les renouvellements concurrents. Terminez la session avec `POST /api/auth/logout`.
- L’administration utilise `apiFetch` de `core/admin/lib/api.ts`, les cookies de session, Redis et `X-MDHAPS-Session`. Réglez `ADMIN_ORIGINS` selon la [configuration](configuration.md). N’intégrez jamais les clés de service au code du navigateur ni aux variables d’environnement publiques.

## Enregistrer les préférences du profil

Lisez `profile_key` et les préférences actuelles avec `GET /api/auth/session/appearance`. Pour `PATCH /api/auth/session/appearance`, la clé, une session de navigateur valide, une origine autorisée et l’en-tête `X-MDHAPS-Session: 1` restent obligatoires. Si le compte a changé, l’API renvoie `409`.

Le format des requêtes habituelles reste inchangé. Pour une mise à jour conditionnelle, ajoutez un objet `expected` contenant les anciennes valeurs des champs que vous modifiez, sans ajout ni omission (`accent_color`, `theme`, `locale`). Chaque préférence accepte `null`. Si vous changez uniquement le thème de `light` à `dark`, donnez à `expected` la valeur `{"theme":"light"}`.

L’API vérifie et enregistre les valeurs en une seule opération atomique. En cas d’écart, elle renvoie `412` sans modifier aucun champ. Mettez à jour l’API avant les interfaces pour permettre les nouvelles tentatives conditionnelles.

## Écrire un brouillon sans écraser les modifications

Utilisez un site de test doté du schéma standard `post`. Chargez une clé possédant `content:read` et `content:write` dans `MDHAPS_API_KEY`. Choisissez une adresse unique. Exécutez une seule fois la requête de création.

```bash
curl -fsS "$API/content/post" \
  -H "X-API-Key: $MDHAPS_API_KEY" -H "Content-Type: application/json" \
  -d '{"slug":"integration-demo","status":"draft","fields":{"title":"First draft","body":"<p>Hello</p>"}}'
curl -fsS "$API/content/post/integration-demo" -H "X-API-Key: $MDHAPS_API_KEY"
```

1. Lisez `version`. Utilisez sa valeur comme `expected_version` dans le corps JSON de `PUT /api/content/post/integration-demo`. Remplacez la version d’exemple ci-dessous par la valeur lue.

```json
{ "expected_version": 1, "fields": { "title": "Revised draft" } }
```

2. En cas de `409`, gardez vos modifications locales, récupérez le contenu à jour et résolvez le conflit avant de renvoyer. Pour `422`, vérifiez champs obligatoires, contraintes du schéma et validation des extensions. Pour `401` ou `403`, contrôlez la validité des identifiants et les droits.
3. La publication nécessite `content:publish`. Pour `POST /api/content/post/integration-demo/publish`, passez `expected_version` dans la chaîne de requête. Si des approbations sont requises, suivez le circuit éditorial de l’administration. Vérifiez le résultat public sans identifiants.

## GraphQL et TypeScript

Le schéma GraphQL en lecture seule suit les types de contenu actifs. Utilisez le champ au singulier avec `slug` pour une fiche ou `postList` pour une collection. Vérifiez le tableau `errors` même en cas de HTTP 200. Les écritures utilisent REST. L’introspection est désactivée en production.

```bash
curl -fsS "$API/graphql" -H "Content-Type: application/json" \
  -d '{"query":"{ postList(page: 1, limit: 10, sort: \"slug\") { total pages items { slug status } } }"}'
```

Dans un projet TypeScript de l’espace de travail utilisant `@mdhaps/sdk`, l’URL de base inclut `/api`. Créez un client par session utilisateur pour isoler les identifiants.

```ts
import { createClient } from '@mdhaps/sdk';

const client = createClient({ apiUrl: 'http://127.0.0.1:8020/api' });
const page = await client.getContent('post', { page: 1, limit: 10 });
console.log(page.items.map((post) => post.slug));
```

Générez les types de champs depuis la racine après avoir défini `MDHAPS_API_KEY` avec `content_types:read`. Régénérez-les après modification du schéma ou des extensions et lancez le contrôle de types de l’application qui les utilise.

```bash
pnpm --filter @mdhaps/codegen build
node packages/codegen/dist/index.js --api-url "$API" --out mdhaps-types.d.ts
```

## Vérifier et traiter les webhooks

1. Enregistrez un destinataire HTTPS, choisissez parmi `GET /api/webhooks/events` des événements comme `content.published` et conservez le secret d’abonnement en lieu sûr. Utilisez `POST /api/webhooks/{webhook_id}/test` avant d’activer les actions métier.
2. Vérifiez `X-Webhook-Signature` à partir du JSON analysé puis sérialisé avec les clés triées et le formatage par défaut de Python. L’expéditeur signe cette représentation. Reproduisez exactement le code de `core/api/app/core/webhooks.py`, échappement et espaces compris. Refusez toute signature absente ou invalide.

```python
import hashlib
import hmac
import json

def valid(body: bytes, secret: str, signature: str) -> bool:
    payload = json.dumps(json.loads(body), sort_keys=True).encode("utf-8")
    expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, expected)
```

3. Dédupliquez par abonnement et `X-Webhook-Event-ID`, enregistrez durablement l’événement avant de répondre `2xx` et traitez les opérations lentes de façon asynchrone. Consultez les tentatives d’envoi sous `GET /api/webhooks/{webhook_id}/deliveries`. Garantissez que répéter le traitement d’un même événement reçu deux fois reste sans risque.

Une section du champ `blocks` peut avoir un `_block_id` de 32 caractères hexadécimaux en minuscules. Conservez-le lors des modifications, déplacements, exports et imports. Une traduction liée reprend le même identifiant. Attribuez des identifiants distincts aux copies. Chaque identifiant doit être unique dans une fiche ou une traduction.

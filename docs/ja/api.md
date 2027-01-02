# API と外部連携

## 最初のページを読む

API を起動し管理画面で記事を公開します。端末の例は Bash、curl、ローカル開発用ポートを使います。デプロイ済みのサイトでは公開 HTTPS オリジンを使います。メソッド、パス、クエリパラメーターは [HTTP リファレンス](routes.md)、リクエストと応答のモデルは開発中に `/docs` を開いて確認します。

```bash
API=http://127.0.0.1:8020/api
curl -fsS "$API/health/ready"
curl -fsS "$API/content/post?page=1&limit=10"
```

`items` を読み、`page` を `pages` まで進めます。項目の `slug` を使って `GET /api/content/{content_type}/{slug}` を呼びます。`fields` の構造はコンテンツタイプで決まります。公開読み取りでは公開済みのものが返り、下書きしかない場合は空の一覧になります。対象言語を有効にし、`locale=ru` を渡すと言語別の一覧を取得できます。

`GET /api/content/{content_type}/{slug}` の応答にある `published_locales` は、公開済みの翻訳がある有効な言語の一覧です。下書きのプレビューではこの項目に依存しないでください。`hreflang` には主言語も加え、各ページを表示できることを確認します。

`post` と `page` の URL に `?include_translation=ru` を付けると、原文と翻訳 1 件を一度に取得できます。`published_translation` には、有効な言語で公開された翻訳の `fields` と `meta` が入ります。原文のフィールドはそのままです。翻訳がない場合や未公開の場合、または `draft_token` を使用した場合、このオブジェクトは返されません。

## 認証情報を選ぶ

- サービスの場合、`api_keys:manage` 権限のある管理者が設定 → API キーでキーを作成します。一度だけ表示される秘密値をサーバーのシークレットストアにコピーし、期限を設け、必要な[権限](roles.md)だけを付与します。`X-API-Key` か `Authorization: Bearer` を渡します。マシン用キーでユーザー管理やキーの追加発行はできません。
- ユーザー連携ではメールアドレスとパスワードを HTTPS で `POST /api/auth/login` に JSON として送ります。アクセストークンは Bearer で渡します。期限切れ時は `POST /api/auth/refresh` に `refresh_token` を一度だけ渡して両トークンを同時に置換し、並行する更新は直列化します。`POST /api/auth/logout` でセッションを終えます。
- 管理画面は `apiFetch`（`core/admin/lib/api.ts` 内）、セッション Cookie、Redis、`X-MDHAPS-Session` を使います。[設定方法](configuration.md)に従い `ADMIN_ORIGINS` を設定します。サービスキーをブラウザーのコードや公開環境変数に埋め込まないでください。

## プロフィールの設定を保存する

`GET /api/auth/session/appearance` で `profile_key` と現在の設定を取得します。`PATCH /api/auth/session/appearance` には引き続き、このキーと有効なブラウザーセッション、許可されたオリジン、`X-MDHAPS-Session: 1` ヘッダーが必要です。アカウントが切り替わっている場合は `409` が返ります。

通常のリクエスト形式は変わりません。条件付きで更新するには、変更するフィールド（`accent_color`、`theme`、`locale`）の変更前の値だけを過不足なく `expected` オブジェクトに指定します。各設定の値には `null` を指定できます。テーマだけを `light` から `dark` に変える場合は `expected` に `{"theme":"light"}` を指定します。

API は値の照合と保存を一つの不可分な操作として実行します。一つでも値が異なれば `412` を返し、どのフィールドも更新しません。条件付き再送を利用できるよう、先に API を更新してから各画面を更新してください。

## 編集中の内容を上書きせずに下書きを保存する

標準の `post` スキーマがあるテストサイトを使います。`content:read` と `content:write` を持つキーを `MDHAPS_API_KEY` に読み込み、一意のアドレスを選びます。作成リクエストは一度だけ実行します。

```bash
curl -fsS "$API/content/post" \
  -H "X-API-Key: $MDHAPS_API_KEY" -H "Content-Type: application/json" \
  -d '{"slug":"integration-demo","status":"draft","fields":{"title":"First draft","body":"<p>Hello</p>"}}'
curl -fsS "$API/content/post/integration-demo" -H "X-API-Key: $MDHAPS_API_KEY"
```

1. `version` を読み、`expected_version` として `PUT /api/content/post/integration-demo` の JSON 本文に渡します。以下の例のバージョンを読み取った値に差し替えます。

```json
{ "expected_version": 1, "fields": { "title": "Revised draft" } }
```

2. `409` では手元の編集を保ち、最新の内容を取得して競合を解消してから再送します。`422` では必須項目、スキーマの制約、プラグインの検証を確認します。`401` や `403` では認証情報の有効性と権限を確認します。
3. 公開には `content:publish` が必要です。`POST /api/content/post/integration-demo/publish` ではクエリ文字列に `expected_version` を渡します。承認が必要な場合は管理画面の編集フローを使います。認証情報なしで公開結果を確認します。

## GraphQL と TypeScript

読み取り専用の GraphQL スキーマは有効なコンテンツタイプに従います。1 件なら単数形のフィールドに `slug` を指定し、一覧なら `postList` を使います。HTTP 200 でも `errors` 配列を確認します。書き込みは REST を使います。本番ではイントロスペクションは無効です。

```bash
curl -fsS "$API/graphql" -H "Content-Type: application/json" \
  -d '{"query":"{ postList(page: 1, limit: 10, sort: \"slug\") { total pages items { slug status } } }"}'
```

`@mdhaps/sdk` を使うワークスペースの TypeScript プロジェクトではベース URL に `/api` を含めます。ユーザーセッションごとにクライアントを作り認証情報を分離します。

```ts
import { createClient } from '@mdhaps/sdk';

const client = createClient({ apiUrl: 'http://127.0.0.1:8020/api' });
const page = await client.getContent('post', { page: 1, limit: 10 });
console.log(page.items.map((post) => post.slug));
```

`MDHAPS_API_KEY` に `content_types:read` 権限付きのキーを設定後、ルートから項目の型を生成します。スキーマやプラグインの変更後は再生成し、利用側で型チェックを行います。

```bash
pnpm --filter @mdhaps/codegen build
node packages/codegen/dist/index.js --api-url "$API" --out mdhaps-types.d.ts
```

## Webhook を検証して処理する

1. HTTPS 受信先を登録し、`GET /api/webhooks/events` から `content.published` などのイベントを選び、購読用の秘密鍵を安全に保管します。業務処理を有効にする前に `POST /api/webhooks/{webhook_id}/test` を使います。
2. `X-Webhook-Signature` の検証では解析した JSON のキーを Python でソートし、既定の書式でシリアライズします。送信側はこの表現に署名します。エスケープや空白を含め `core/api/app/core/webhooks.py` のコードを正確に再現します。署名がない場合や不正な場合は拒否します。

```python
import hashlib
import hmac
import json

def valid(body: bytes, secret: str, signature: str) -> bool:
    payload = json.dumps(json.loads(body), sort_keys=True).encode("utf-8")
    expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, expected)
```

3. 購読と `X-Webhook-Event-ID` で重複を除き、イベントを永続化してから `2xx` を返します。時間のかかる処理は非同期で行います。`GET /api/webhooks/{webhook_id}/deliveries` で配信試行を確認します。イベントが重複しても安全に再試行できるようにします。

`blocks` フィールド内のセクションには、小文字の 16 進数 32 桁の `_block_id` を設定できます。編集、移動、エクスポート、インポートの際も保持し、対応する翻訳には同じ ID を渡します。複製には新しい ID を割り当ててください。各レコード内または各翻訳内で ID を重複させないでください。

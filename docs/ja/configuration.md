# 設定とサービスの境界

## 各設定を読み込むプロセス

API の設定は `core/api/.env` またはサービスの環境に置きます。本番の値はソースアーカイブの外に保管します。変更後は対象プロセスを再起動します。`NEXT_PUBLIC_` で始まる変数はブラウザーから参照でき、ビルド時に埋め込まれることがあります。認証情報にはこの接頭辞を絶対に使わないでください。[変数一覧](routes.md)を参照します。

| プロセス | 設定と確認事項 |
| ------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| API | `ENVIRONMENT`、`DEBUG`、`API_HOST`、`API_PORT`。本番設定でデバッグを無効にしてデプロイします。対象のインターフェースだけにバインドします。 |
| API セッション | `SECRET_KEY` と `JWT_SECRET_KEY`。各 32 文字以上の乱数を独立に生成します。全ワーカーで同じ値を共有します。交換時は再認証を予定します。 |
| データ | `DATABASE_URL`、`REDIS_URL`、`CONFIG_DIR`、`UPLOADS_DIR`、`BACKUPS_DIR`。API、スケジューラー、保守作業で同じ絶対パスを使います。 |
| 管理画面のビルド | 本番の `ADMIN_BASE_PATH` は通常 `/admin` です。`NEXT_PUBLIC_API_URL` は公開 API のオリジン、同一オリジンなら空にします。いずれの変更後も再ビルドします。 |
| テーマの実行時 | `MDHAPS_API_URL` は `/api` を含むサーバー用 URL で、SDK のサーバー設定ではビルド時の URL に優先します。両側の `REVALIDATE_SECRET` を合わせ、API に `THEME_REVALIDATE_URL` を設定します。 |

## ローカル接続例

次の例は API を `core/api` から実行し、リポジトリの Redis をポート 6381 に割り当てた場合です。初期設定にはローカルインストーラーを使い、更新時は既存の秘密値を維持します。

```dotenv
DATABASE_URL=sqlite+aiosqlite:///../../data/mdhaps.db
REDIS_URL=redis://127.0.0.1:6381/0
CORS_ORIGINS=["http://127.0.0.1:3010","http://127.0.0.1:3011"]
ADMIN_ORIGINS=["http://127.0.0.1:3011"]
APPEARANCE_ORIGINS=["http://127.0.0.1:3010"]
THEME_REVALIDATE_URL=http://127.0.0.1:3010/api/revalidate
```

PostgreSQL では `postgresql+asyncpg` スキームを使い URL の認証情報をエンコードします。保守用の接続を確保します。API 接続プールの上限はプロセスごとの `DB_POOL_SIZE` と `DB_POOL_MAX_OVERFLOW` の合計にプロセス数を掛けた値です。制限を上げる前に `GET /api/health/operations/pool` を監視します。

## 任意の Grafana 監視

独立した監視スタックを起動する前に、環境または追跡対象外の環境ファイルで `GF_SECURITY_ADMIN_PASSWORD` を Docker Compose に渡します。固有のパスワードを使います。Grafana は新規データベースの初期化時に使用します。導入済みなら Grafana 内で変更します。

```sh
docker compose -f infra/docker/docker-compose.observability.yml up -d
docker compose -f infra/docker/docker-compose.observability.yml ps
```

スタックのポートは `127.0.0.1` に公開されます。ホストで Compose が示したポートから Grafana を開きます。

## デプロイを検証する

1. `ALLOWED_HOSTS` に実際のホスト名を設定します。信頼するブラウザーオリジンをスキームとポート付きで列挙します。Cookie のホストは統一します。信頼済みのプロキシからの転送だけを設定します。データベース、Redis、検索、プラグインホストは外部公開しません。
2. `GET /api/health/live` と `GET /api/health/editorial` を確認します。ログインして再読み込みし、下書きを保存してプレビューを開きます。Redis の切断は更新、失効、流量制限に影響します。利用開始前に依存サービスの稼働を確認します。
3. 任意の[検索](search.md)、[アクセス解析](analytics.md)、[フォーム](forms.md)、[プラグイン](plugins.md)を 1 つずつ有効にします。実操作とログを確認してから次のサービスに進みます。

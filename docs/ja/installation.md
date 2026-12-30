# MDHAPS のインストールと更新

**`2.0.0-rc.1` はまだ公開されていません。隔離されたテスト用コピーだけで使用してください。更新前に以前のコードを保存し、データをバックアップして、元に戻せることを確認します。**

開発用のワークステーションではローカル起動ツールを使います。ループバックにバインドして Next.js を開発モードで起動します。公開サイトには専用サーバーで Linux または Windows Server のインストーラーを使います。これらのスクリプトはパッケージを導入し、サービスやプロキシ設定を変更します。証明書を発行する場合もあります。

## ソースを選ぶ

ローカルのアーカイブのチェックサムを確かめ、新しいディレクトリに展開します。親ディレクトリから開始し、`package.json` に `2.0.0-rc.1` と表示されることを確認してください。

1.9.1 または `2.0.0-beta.2` から更新する場合は、データベースを `031` から `032` に移行してください。サイトのコピーでマイグレーション `032` の所要時間を測ってください。更新中は書き込みを停止し、バックアップとタグのインデックスに必要なディスク容量を確保してください。

```sh
cd mdhaps-2.0.0-rc.1
node -p "require('./package.json').version"
```

## ローカルの前提条件

- Node.js `>=24.24.0 <25`、pnpm `8.15.0`、Python `3.12`（`venv` と `pip` を含む）。
- Docker と `up --wait` 対応の Compose v2、または既存の Redis。外部インスタンスを使う場合はチェック前に `MDHAPS_REDIS_URL` を設定します。管理セッションには Redis が必須です。
- 依存パッケージのレジストリへの通信と書き込み可能な作業ディレクトリ。Windows では `D:\Projects\MDHAPS-CMS` のようにドライブ文字を大文字にします。
- SQLite は同梱されています。PostgreSQL 接続には既存データベースとスキーマを作成・移行できるユーザーが必要です。

必要に応じて指定版の pnpm をインストールします。この npm のグローバルコマンドはマシンのパッケージマネージャーを変更します。自動検出で誤った Python が選ばれる場合は `MDHAPS_PYTHON` に実行ファイルを指定します。

```sh
npm install -g pnpm@8.15.0
node install.js --check
```

事前チェックはソースツリーを読み込み、ツールのバージョンを確認します。パッケージ導入、データベース作成、コンテナ起動、外部データベース接続は行いません。実際の導入前に Docker デーモンの稼働を確認します。

## 初回のローカル実行

```sh
node install.js
node start.js --check
node start.js
```

求められたら管理者のメールアドレスと使い回していないパスワードを入力します。8 文字以上、UTF-8 で 72 バイト以内にします。インストーラーは確認を求め、対話入力中のパスワードを隠します。

1. `.venv` を作成し、`core/api/requirements.txt` と `pnpm-lock.yaml` に従って依存関係を導入し、SDK をビルドします。
2. 外部 Redis の URL が未設定なら Compose は `127.0.0.1:6381` で Redis だけを起動します。インストーラーはアプリ、セッション、再検証用のランダムな秘密鍵を含む `core/api/.env` を作成します。非公開で保管します。
3. Redis を確認し、`core/api/app/db/init_db.py` と同じ移行、ロール作成、管理者作成を実行します。既定のローカルデータベースは `data/mdhaps.db` です。
4. `node start.js --check` で導入済みファイル、空きポート、API 設定、Redis を確認します。起動ツールは `/api/health/editorial` が準備できてから両フロントエンドを起動します。初回は Next.js のコンパイルで応答に時間がかかる場合があります。

| 構成要素 | 既定 URL | ポートの上書き |
| --------- | -------------------------------------------------------- | ------------- |
| サイト | [http://127.0.0.1:3010](http://127.0.0.1:3010) | `THEME_PORT` |
| 管理画面 | [http://127.0.0.1:3011](http://127.0.0.1:3011) | `ADMIN_PORT` |
| API       | [http://127.0.0.1:8020/docs](http://127.0.0.1:8020/docs) | `API_PORT`    |

管理画面と API は常に同じホスト名を使います。起動時に `config/theme-settings.json` から有効なテーマを読み込みます。既定テーマのポートは `3010`、Studio は `3012` です。`Ctrl+C` で起動ツールを停止しても Compose のサービスは稼働します。API 終了後に付属の Redis だけを停止するには `docker compose stop redis`、再開するには `docker compose up -d --wait redis` を実行します。

## サンプル付きで Studio をインストールする

新しいサイトでは初回インストール時に Studio を選びます。空のデータベースと設定ディレクトリを用意してください。6 件のコンテンツと 54 件の翻訳が作成されます。[Studio](http://127.0.0.1:3012/services/house?lang=ar) を開き、文字が右から左に表示されることを確認します。再インストールしても編集内容は保持されます。標準サイトではこの手順を省略してください。

```sh
node install.js --check --theme studio
node install.js --theme studio
node start.js --check
node start.js
```

## ローカルの自動化

導入ステップの環境から `MDHAPS_ADMIN_EMAIL` と `MDHAPS_ADMIN_PASSWORD` を渡します。パスワードをシェル履歴、ログ、リポジトリに残さないでください。対話端末ではこのステップだけに非表示で入力できます。CI では両方の値をシークレットストアから注入して `node install.js --yes` を直接実行します。認証情報が欠けていると依存関係の導入前にエラーになります。

```bash
(
  export MDHAPS_ADMIN_EMAIL=admin@example.com
  read -rsp 'Administrator password: ' MDHAPS_ADMIN_PASSWORD
  export MDHAPS_ADMIN_PASSWORD
  node install.js --yes
)
```

```powershell
$env:MDHAPS_ADMIN_EMAIL = 'admin@example.com'
$secret = Read-Host 'Administrator password' -AsSecureString
try {
    $env:MDHAPS_ADMIN_PASSWORD = [Net.NetworkCredential]::new('', $secret).Password
    node install.js --yes
    if ($LASTEXITCODE) { throw 'Installation failed' }
} finally {
    Remove-Item Env:\MDHAPS_ADMIN_PASSWORD -ErrorAction SilentlyContinue
    $secret.Dispose()
}
```

| 任意の設定 | 例 | 効果 |
| --------------------- | ---------------------------------------------------------- | ------------------------------------------------------------------------------ |
| `MDHAPS_DATABASE_URL` | `postgresql+asyncpg://user:password@127.0.0.1:5432/mdhaps` | ローカルに PostgreSQL を使います。URL 内の認証情報はパーセントエンコードします。 |
| `MDHAPS_REDIS_URL` | `redis://127.0.0.1:6379/2` | 指定した Redis を使い Docker を省略します。既存インスタンスでは `rediss://` も使えます。 |
| `MDHAPS_PYTHON` | `C:\Python312\python.exe` | 仮想環境を作成するインタープリターです。 |

ソース更新後に同じ管理者メールアドレスで導入を繰り返すと、依存関係の修復やローカル開発環境の移行ができます。既存パスワードと生成済みの秘密鍵は保持されます。手作業で作った `core/api/.env`、管理元不明の SQLite、管理下の環境での接続 URL 変更は拒否されます。新規サイトは空のディレクトリに作り、バージョン変更前にデータと認証情報を別に保存します。

## 次のステップ

管理画面にログインし、[最初のサイトを作る](first-site.md)に進みます。追加サービスは[検索](search.md)、[アクセス解析](analytics.md)、[プラグイン](plugins.md)を参照します。サーバーの自動導入と更新には[サーバーへのデプロイ](production.md)、データ保護には[バックアップと復元](recovery.md)、チェック失敗時には[トラブルシューティング](troubleshooting.md)を参照してください。

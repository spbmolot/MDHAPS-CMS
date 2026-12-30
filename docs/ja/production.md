# サーバーへのインストール、更新、監視

**`2.0.0-rc.1` はまだ公開されていません。隔離されたテスト用コピーだけで使用してください。更新前に以前のコードを保存し、データをバックアップして、元に戻せることを確認します。**

サイト、サービス名、選んだポート、プロキシ設定を MDHAPS が専有できる隔離サーバーでサービス用インストーラーを使います。ワークステーションでは[ローカルインストーラー](installation.md)を使います。既存環境の変更前に保守時間を確保し、[復元テスト済みのバックアップ](recovery.md)を用意します。

## 事前準備

1. `apt-get` と `systemd` がある Ubuntu か Debian、または管理者権限のある Windows Server を用意します。Python `3.12` が使えるシステムを選びます。ビルドには Node.js `>=24.24.0 <25` と pnpm `8.15.0` が必要です。システムパッケージを導入する場合があるので管理者として実行する前にスクリプトを確認します。
2. ドメインをホストに向けます。ポート `80` と `443` への通信を許可し、IPv4 と IPv6 のレコードを確認します。内部ポートはローカルプロセス用に確保します。既存のプロキシやロードバランサーで TLS を終端する場合は、開通前にオリジンと転送設定を調整します。
3. ブラウザーセッション専用の Redis を用意します。Linux ではローカルに導入します。Windows では通常 `127.0.0.1:6379` または `MDHAPS_REDIS_URL` が示す既存サーバーを使います。任意の `MDHAPS_REDIS=1` で選べる Memurai Developer は[提供元の FAQ](https://www.memurai.com/faq)にあるとおり開発とテスト専用です。
4. 小規模サイトなら SQLite を選ぶか、空の PostgreSQL データベースとその所有者、互換クライアントツールを用意します。どのサーバー用インストーラーも PostgreSQL データベースは作成しません。依存関係、ビルド、アップロード、一時復元、バックアップ用の容量を確保します。
5. リリースのチェックサムを検証し、配置先とは別のディレクトリに展開して残しておきます。非公開リポジトリでは信頼できるチェックアウト先を `MDHAPS_SOURCE_DIR` で渡します。リポジトリの URL にアクセストークンを入れないでください。

## Linux と nginx、systemd

ソースディレクトリで実行します。対話型インストーラーは配置先、ドメイン、ポート、サービス、データベース、管理者の認証情報を尋ねます。既定の配置先は `/var/www/mdhaps` です。

```bash
sudo MDHAPS_SOURCE_DIR="$PWD" bash deploy/installers/install.sh
```

無人インストールでは保護されたジョブ変数で `MDHAPS_ADMIN_PASSWORD` を渡します。例のドメインとアドレスを置き換えます。次のコマンドは Certbot 経由で Let's Encrypt 証明書を要求し、検索を有効にして ClickHouse は無効のままにします。1 サイトで使う導入方法は 1 種類にします。

```bash
sudo --preserve-env=MDHAPS_ADMIN_PASSWORD \
  MDHAPS_NONINTERACTIVE=1 MDHAPS_SOURCE_DIR="$PWD" \
  MDHAPS_INSTALL_DIR=/var/www/mdhaps MDHAPS_DOMAIN=cms.example.org \
  MDHAPS_ADMIN_EMAIL=admin@example.org MDHAPS_DB=sqlite \
  MDHAPS_HTTPS=1 MDHAPS_LE_EMAIL=admin@example.org \
  MDHAPS_SEARCH=1 MDHAPS_ANALYTICS=0 bash deploy/installers/install.sh
```

ホストから次を確認します。`systemd` が利用できないとサービスを開始せずにファイルだけ作成することがあります。その場合は未完了として扱います。

```bash
sudo nginx -t
sudo systemctl status mdhaps-api mdhaps-admin mdhaps-theme mdhaps-plugins --no-pager
sudo systemctl list-timers mdhaps-backup.timer
sudo journalctl -u mdhaps-api -u mdhaps-admin -u mdhaps-theme -n 60 --no-pager
```

## Windows Server と IIS、NSSM

ソースディレクトリで Windows PowerShell を管理者として開きます。インストーラーは Chocolatey、IIS URL Rewrite と ARR、NSSM、必要に応じて win-acme を使います。Redis 接続を先に準備します。既定の配置先は `C:\Sites\mdhaps` です。

```powershell
$env:MDHAPS_SOURCE_DIR = (Get-Location).Path
.\deploy\installers\install.ps1
```

無人インストールでは `MDHAPS_ADMIN_PASSWORD` と `MDHAPS_REDIS_URL` を隔離した環境構築プロセスに渡します。開始前にサンプル値を置き換えます。この構成は既存の Redis を使います。Windows 用インストーラーでは ClickHouse を導入しません。

```powershell
$env:MDHAPS_NONINTERACTIVE = '1'
$env:MDHAPS_SOURCE_DIR = (Get-Location).Path
$env:MDHAPS_INSTALL_DIR = 'C:\Sites\mdhaps'
$env:MDHAPS_DOMAIN = 'cms.example.org'
$env:MDHAPS_ADMIN_EMAIL = 'admin@example.org'
$env:MDHAPS_DB = 'sqlite'
$env:MDHAPS_HTTPS = '1'
$env:MDHAPS_LE_EMAIL = 'admin@example.org'
$env:MDHAPS_REDIS = '0'
$env:MDHAPS_SEARCH = '1'
.\deploy\installers\install.ps1
```

サービス状態、バックアップタスク、インストーラーのログを確認します。

```powershell
Get-Service -Name mdhaps-api,mdhaps-admin,mdhaps-theme,mdhaps-plugins
Get-ScheduledTaskInfo -TaskName 'MDHAPS backup'
Get-Content -LiteralPath 'C:\Sites\mdhaps\logs\install.log' -Tail 60
```

## インストーラーのパラメーター

| 変数                                                                               | 意味                                                                                                                                                      |
| ---------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `MDHAPS_SITE_NAME`、`MDHAPS_DOMAIN`                                                | サイト名とホスト名。スキームやパスは含めません。                                                                                                          |
| `MDHAPS_THEME` | 新規の Studio サイトには `MDHAPS_THEME=studio` を指定します。初期値は `default` です。サンプルには空のデータベースと設定ディレクトリが必要です。更新時は選択済みのテーマを維持します。インストーラーは API の有効なテーマを確認し、稼働中のビルドのバージョン、言語、ブロックをマニフェストと照合します。 |
| `MDHAPS_PORT_API`、`MDHAPS_PORT_ADMIN`、`MDHAPS_PORT_THEME`、`MDHAPS_PORT_PLUGINS` | 内部ポートの既定の開始値は `8020`、`3011`、`3010`、`8030` です。重複しない空きポートを使います。                                                          |
| `MDHAPS_DB`                                                                        | `sqlite` または `postgresql`。PostgreSQL では `MDHAPS_DB_HOST`、`MDHAPS_DB_PORT`、`MDHAPS_DB_NAME`、`MDHAPS_DB_USER`、`MDHAPS_DB_PASSWORD` も指定します。 |
| `MDHAPS_SEARCH`、`MDHAPS_PORT_SEARCH`                                              | `1` でローカル Meilisearch を導入し、`0` で省略します。                                                                                                   |
| `MDHAPS_ANALYTICS`、`MDHAPS_PORT_ANALYTICS`                                        | Linux 専用です。`1` で ClickHouse を導入し、`0` で省略します。                                                                                            |
| `MDHAPS_HTTPS`、`MDHAPS_LE_EMAIL`                                                  | 証明書の自動発行には `1` と連絡先を設定します。                                                                                                           |
| `MDHAPS_OFFSITE_DIR`、`MDHAPS_BACKUP_KEY_FILE`                                     | 外部アーカイブ先と独立した秘密鍵ファイルです。[復元](recovery.md)を参照します。                                                                           |

Linux では追加変数を環境構築時に渡すか、名前を `sudo --preserve-env` に加えます。秘密値は保護されたジョブのステップからだけ渡します。生成された `core/api/.env` と権限を確認し、CI に秘密値を出力しないようにします。サービスの環境だけで指定している設定のコピーを保管します。

新規サーバーで `MDHAPS_SEARCH=0` を指定すると、Meilisearch のローカルインストールを省略し、`core/api/.env` に `SEARCH_ENABLED=false` を書き込みます。ローカル環境に新規インストールした場合も検索は無効です。設定がない既存のサイトでは検索は有効なままです。外部サービスを使うには `SEARCH_ENABLED=true` を設定し、[検索](search.md)を構成します。API を再起動して `core/api` で `python scripts/reindex_search.py` を実行します。

ローカルでは `node start.js` が起動時に使用中のテーマを読み取ります。Studio では `THEME_RUNTIME_URL=http://127.0.0.1:3012/api/theme-runtime` を設定し、`THEME_REVALIDATE_URL` を空にします。Default はポート `3010` の `/api/revalidate` を使います。ポートは `THEME_PORT` で変更できます。テーマを切り替えたらアプリを再起動します。

## 準備確認と監視

コマンド例のオリジンを置き換えます。公開サービスの確認はサイトのネットワーク外からも行い、ログイン前に TLS 証明書と HTTP からのリダイレクトを検証します。本番の管理画面へのログインには HTTPS と `ADMIN_ORIGINS` でのオリジンの完全一致が必要です。

```bash
cd /var/www/mdhaps
curl -fsS https://cms.example.org/api/health/ready
curl -fsS https://cms.example.org/api/health/editorial
core/api/venv/bin/python deploy/operations/monitor.py public --url https://cms.example.org
```

```powershell
Set-Location C:\Sites\mdhaps
Invoke-RestMethod https://cms.example.org/api/health/ready
Invoke-RestMethod https://cms.example.org/api/health/editorial
.\core\api\venv\Scripts\python.exe deploy\operations\monitor.py public --url https://cms.example.org
```

- `/api/health/live` で API プロセス、`/api/health/ready` で公開の準備、`/api/health/editorial` でデータベースとセッションストアを確認します。Redis 障害で編集者が作業できないときも読者にはページが見えることがあります。
- `/admin/login` にログインし、アップロードと言語別ページを確認します。検索が有効なら索引も確認します。存在しないページが HTTP 404 を返すことを確認します。確認済みの[プラグイン](plugins.md)だけを承認し同期します。
- `/api/health/operations` でキューとデータベースを確認します。監視キーの権限は `operations:read` に限定し、監視設定はサイト外で監視アカウントだけが参照できるようにします。`test-alert` で配信を確認し、`check` を定期実行します。`accept` モードではテストコンテンツの公開と削除を行うため、隔離されたステージングサイトを使います。検索は有効な場合にのみ確認します。

Linux 用の監視ファイル例です。Windows では絶対パスを `C:/Sites/mdhaps` などのローカルパスに置き換えます。先に外部バックアップ用のマーカーを設定します。すべての仮の値を差し替え、実際のアラート受信先を使います。

```json
{
  "MDHAPS_MONITOR_URL": "https://cms.example.org",
  "MDHAPS_MONITOR_OWNER": "ops-on-call",
  "MDHAPS_MONITOR_ALERT_URL": "https://alerts.example.org/replace-me",
  "MDHAPS_MONITOR_API_KEY": "replace-me",
  "MDHAPS_MONITOR_DISK": "/var/www/mdhaps",
  "MDHAPS_MONITOR_BACKUP_MARKER": "/var/www/mdhaps/config/.last-offsite-backup.json",
  "MDHAPS_MONITOR_STATE": "/var/lib/mdhaps-monitor/incidents.json"
}
```

```bash
core/api/venv/bin/python deploy/operations/monitor.py test-alert --config /etc/mdhaps/monitor.json --config-only
core/api/venv/bin/python deploy/operations/monitor.py check --config /etc/mdhaps/monitor.json --config-only
```

```powershell
.\core\api\venv\Scripts\python.exe deploy\operations\monitor.py test-alert --config C:\Ops\monitor.json --config-only
.\core\api\venv\Scripts\python.exe deploy\operations\monitor.py check --config C:\Ops\monitor.json --config-only
```

## 稼働中のサーバーを更新する

1. ディスクの空き容量、ツールのバージョン、最後に復元できるアーカイブを確認します。現在のコミットかリリースディレクトリを記録します。書き込みを停止し、バックアップの終了を待ちます。先にステージングのコピーで試します。サイトのコピーでマイグレーション `032` の所要時間を測ってください。更新中は書き込みを停止し、バックアップとタグのインデックスに必要なディスク容量を確保してください。
2. 新リリースを別のディレクトリに展開し、導入済みのサイトから更新ツールを実行します。`MDHAPS_SOURCE_DIR` には新しいソースツリーのディレクトリを指定します。既定では `before-update` アーカイブを作成します。スクリプトはサービス停止、データベース移行、アプリ再ビルド、検索インデックス更新を行うことがあります。
3. 準備確認と実際のログインを繰り返します。定期バックアップと監視の再開を確認します。更新失敗時は通信を止めたまま[復元手順](recovery.md)に従います。

```bash
sudo MDHAPS_SOURCE_DIR=/srv/releases/mdhaps-2.0.0-rc.1 bash /var/www/mdhaps/deploy/installers/update.sh
```

```powershell
$env:MDHAPS_SOURCE_DIR = 'C:\Releases\mdhaps-2.0.0-rc.1'
& 'C:\Sites\mdhaps\deploy\installers\update.ps1'
```

Git を直接追跡する場合は `MDHAPS_SOURCE_DIR` を解除し、同じ更新ツールで Linux なら `--ref`、Windows なら `-Ref` の後にレビュー済みのタグかコミットを指定します。ローカルコピーでは新しいパスを渡さない限り保存済みのソースパスを使います。更新チェック用の公開 URL を変えるには `MDHAPS_SITE_URL` を設定します。

API を単独で稼働させるには、プロジェクトのルートでイメージをビルドします。以下の例は Python 3.12 を使います。データ、設定、アップロード、バックアップには永続ボリュームを用意し、接続情報と 2 つの秘密鍵を環境変数で渡します。Linux サービスの例は `ENVIRONMENT=production` で `core/api/start.sh` を起動します。再起動後に `GET /api/health/ready` を確認してください。データベースが利用できないときは HTTP 503 が返ります。

```sh
docker build -t mdhaps-api:2.0.0-rc.1 -f core/api/Dockerfile .
```

# リリース確認と当番運用

`deploy/operations/monitor.py` は Python 3.11 以降と API 環境の `httpx` で実行します。サイトのネットワーク外にある別マシンで公開 HTTPS アドレスを確認します。全モードで証明書とホスト名を検証します。内部認証局を使う場合は `--ca-file /path/to/ca.pem` を指定します。アラート受信先もこのファイルで検証できる必要があります。明示オプション `--allow-loopback-http` は `127.0.0.1`、`::1`、`localhost` でのローカルテスト専用です。

## PostgreSQL の接続プール

`GET /api/health/operations` は `database_pool` を含みます。検索やキャッシュのネットワーク確認を省いてこの部分だけ取得するには `GET /api/health/operations/pool` を `operations:read` 権限で要求します。SQLite は `null` を返します。プロセスを直接ポーリングするか、インスタンスと PID ごとにまとめます。監視の認可でもデータベースを使います。プールが枯渇したら HTTP 503 の件数と `Database pool timeout` のログも確認します。

- `size` は通常の接続数です。`in_use` と `peak_in_use` は追加接続も含みます。`waiting` は今待っているクライアント数、`timeouts` はタイムアウトの累計です。
- `acquire` は接続を開く時間やデータベースの稼働確認を含む取得試行全体を測ります。`wait` はプールが満杯の際にブロックされた時間だけを測り、キャンセルとタイムアウトも含みます。各セクションには `total_ms`、`max_ms`、`counts` のバケット別件数が入ります。`bounds_ms` の上限値は各範囲に含まれます。最後のバケットは最終上限を超える値を数えます。
- カウンターはプロセス単位です。同一プロセスの 2 回のスナップショットの差を取り、対応するバケットをプロセス間で合算します。この方法のパーセンタイルは上限値です。再起動後は新しい系列にします。[負荷環境の集計テスト](../../tests/load/test_metrics.py)を参照します。

接続枠は `processes × (DB_POOL_SIZE + DB_POOL_MAX_OVERFLOW)` です。既定はプロセスごとに 10 + 20 です。PostgreSQL には移行、バックアップ、監視、切り替え時の 2 版同時稼働の余裕を持たせます。`DB_POOL_TIMEOUT_SECONDS`（既定 30 秒）が経過すると API は `Retry-After: 1` 付きで 503 を返します。書き込みの再試行前に現在のレコードの版を確認します。

## 受け入れ確認

リリースのルートで実行します。成功時の JSON では `status` が `ok` です。`checks` 内では `null` が成功を示します。失敗するとゼロ以外の終了コードになります。

```sh
python deploy/operations/monitor.py public --url https://cms.example.org
python deploy/operations/monitor.py accept --url https://stage.example.org
python deploy/operations/monitor.py peak --url https://stage.example.org --rps 5 --seconds 20 --concurrency 4 --p95-ms 1000
```

- `public` はホーム、`/admin` 経由のアクセス、`/admin/login` のフォーム、両 Next.js ビルドのローカルスクリプトとスタイルシート、`/api/health/ready` と `/api/health/editorial` の HTTP ステータスと依存先を確認します。全要求は GET です。Playwright でブラウザーの JavaScript 実行も確認します。
- `public` の成功後、`accept` は Cookie セッションでログインし、更新前後にユーザーを確認します。一意な `post` を公開し、API と `/blog/{slug}` で匿名閲覧し、検索が有効な場合は完全に一致する slug が検索結果に現れるまで待ちます。レコードを削除して API で HTTP 404 を確認しログアウトします。`MDHAPS_MONITOR_SEARCH_TIMEOUT` で検索のタイムアウト秒数を指定します。既定は 30 です。既定テーマとテスト用 Webhook 受信先のある隔離環境を使います。公開は読者から見え、プラグインを起動し、監査記録が残ります。専用編集者の `MDHAPS_MONITOR_EMAIL` と `MDHAPS_MONITOR_PASSWORD` を今回だけプロセスの秘密値として渡します。`verify cleanup of probe-…` が出たら指定された slug を手作業で確認します。
- `peak` は承認済みのテスト環境で別に実行します。サイトで想定する合計の要求レートと p95 許容値を使います。ホーム、ログインフォーム、`/api/content/post?limit=1`、`/api/health/live` に順番に GET 要求を送ります。範囲は毎秒 1～100 件、同時 1～20 件、1～120 秒です。実効スループットとミリ秒単位の p50、p95、p99 を報告します。クライアントが処理中で送信枠を逃した場合、空の応答、200 以外の HTTP ステータス、通信エラー、p95 の許容値超過があれば失敗します。例は対照試験です。実際の通信データと継続試験で必要な規模を決めます。

## 日常の監視

`MDHAPS_MONITOR_OWNER` で指定した当番の技術者が初動を担当します。アラートを有効にする前に HTTPS 受信先と有効な当番連絡経路を設定します。担当者は配信を確認し、公開の制限を編集者に知らせ、サービス責任者に報告します。対応を引き上げる時限を決め、チェック漏れはサイトと独立して追跡します。

設定はリポジトリとリリースディレクトリの外で監視アカウントだけが読めるようにします。以下は `/etc/mdhaps/monitor.json` の例です。Windows では `D:/Sites/mdhaps/config/.last-offsite-backup.json` のようにスラッシュ区切りの絶対パスを使います。同名の JSON 項目より環境変数が優先され、引数 `--url`、`--ca-file`、`--config` はさらに優先されます。

```json
{
  "MDHAPS_MONITOR_URL": "https://cms.example.org",
  "MDHAPS_MONITOR_OWNER": "ops-on-call",
  "MDHAPS_MONITOR_ALERT_URL": "https://alerts.example.org/incoming/replace-me",
  "MDHAPS_MONITOR_API_KEY": "replace-with-operations-read-key",
  "MDHAPS_MONITOR_DISK": "/var/www/mdhaps",
  "MDHAPS_MONITOR_BACKUP_MARKER": "/var/www/mdhaps/config/.last-offsite-backup.json",
  "MDHAPS_MONITOR_STATE": "/var/lib/mdhaps-monitor/incidents.json"
}
```

`operations:read` だけを持つキーを発行します。監視ツールは `X-API-Key` でキーを送り、使用先は `GET /api/health/operations` に限ります。定期確認には編集者パスワードもバックアップ内容へのアクセスも不要です。`DISK` と `BACKUP_MARKER` は監視マシンのファイルシステムを参照します。`check` をサイトのサーバーで実行するか、データボリュームとマーカーを読み取り専用でマウントします。`public` は独立した外部ホストで実行し終了コードで通知します。ローカルだけでは外部経路の問題を見落とすことがあります。

```sh
export MDHAPS_MONITOR_CONFIG=/etc/mdhaps/monitor.json
python deploy/operations/monitor.py test-alert
python deploy/operations/monitor.py check
```

`test-alert` は設定した受信先に `test: true` と状態 `firing`、`resolved` を付けて **実際に** 2 回 POST します。当番が障害の発生と解消の両方を確認できることを確かめます。外部に配信しない試験では `python -m pytest tests/test_operations_monitor.py` を `core/api` から実行します。一時証明書を持つローカル HTTPS 受信先で配信失敗と再試行を試します。

`check --config /etc/mdhaps/monitor.json` を毎分、実行が重ならないように設定します。サイトごとに別の状態ファイルを使います。最初の失敗と復旧時に受信先は `site`、`owner`、`check`、`status`、`detail`、`runbook`、`timestamp`、`test` を含む JSON を受け取ります。HTTP 2xx で配信を確認し、受理された遷移はアトミックに記録します。応答がなく障害が続く場合は次のチェックで再送します。運用指標を取得できなくなっても、該当指標の既存障害は未解決のままにします。

## スケジューラーの設定

信頼できるマシンで運用担当者が定期実行を有効にできます。両例とも `check` だけを実行し、`--config-only` で非公開設定ファイルを読んで環境変数の上書きは無視します。インタープリター、スクリプト、設定の実際のパスを指定します。タスク説明、ユニットファイル、コマンドラインにパスワードや鍵を入れないでください。[サンプル JSON](../../deploy/operations/monitor.example.json) の **コピー** に記入します。有効化前に `test-alert` と `check` を確認します。

### Linux

対話ログインできない専用システムアカウントと同名グループ `mdhaps-monitor` を作成します。`/etc/mdhaps/monitor.json` の所有者を `root:mdhaps-monitor`、権限を `0640` に設定し、グループにディレクトリの通過を許可します。サービスが外部バックアップのマーカーを読め、仮想環境の Python を実行できることを確認します。systemd は `/var/lib/mdhaps-monitor` に非公開の状態ディレクトリを作ります。対象ホストのインストールルートで次を実行します。

```sh
sudo install -m 0644 deploy/operations/mdhaps-monitor.service deploy/operations/mdhaps-monitor.timer /etc/systemd/system/
sudo systemd-analyze verify /etc/systemd/system/mdhaps-monitor.service /etc/systemd/system/mdhaps-monitor.timer
sudo systemctl daemon-reload
sudo systemctl enable --now mdhaps-monitor.timer
systemctl list-timers mdhaps-monitor.timer
sudo journalctl -u mdhaps-monitor.service -n 10
```

タイマーは起動の 30 秒後、以後は前回のチェック終了の 1 分後に動きます。定期実行を止めるには `sudo systemctl disable --now mdhaps-monitor.timer` を実行します。

### Windows

[mdhaps-monitor.xml](../../deploy/operations/mdhaps-monitor.xml) は `C:\Sites\mdhaps` への導入を想定します。`C:\ProgramData\MDHAPS\monitor.json` を作成し、サイト用に `DISK` と `BACKUP_MARKER` を設定します。`STATE` は `C:/ProgramData/MDHAPS/state/incidents.json` など別のディレクトリに置きます。設定の ACL は管理者と `LOCAL SERVICE`（SID `S-1-5-19`、読み取り）に限定します。サービスにマーカーの読み取りを許可し、変更権限は状態ディレクトリに限ります。パス確認後、管理者権限の PowerShell から実行します。

```powershell
$definition = Get-Content -Raw -Encoding UTF8 deploy/operations/mdhaps-monitor.xml
Register-ScheduledTask -TaskName 'MDHAPS-Monitor' -Xml $definition
Get-ScheduledTaskInfo -TaskName 'MDHAPS-Monitor'
```

タスクは毎分実行し、前回が継続中ならスキップします。最新の終了コードは `LastTaskResult` で確認します。`Disable-ScheduledTask -TaskName 'MDHAPS-Monitor'` で定期実行を停止します。

## 障害対応

表は `MDHAPS_MONITOR_*` 変数の接尾辞を示します。しきい値は正の整数にします。

| 確認項目                         | 既定の条件と当番の対応                                                                                                                                                                                                              |
| -------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `site`                           | 外部から DNS と証明書を検証します。プロキシ、テーマサービス、現行リリースの `/_next/static/` の配信状況を調べます。                                                                                                                 |
| `admin`                          | `/admin`、ログインフォーム、`/admin/_next/static/` への経路を調べます。アセット URL がルートを指す場合は `ADMIN_BASE_PATH=/admin` で管理画面を再ビルドします。                                                                      |
| `api`                            | API、PostgreSQL、適用済みマイグレーションを調べます。更新失敗後は通信を止めたまま[切り戻し計画](recovery.md)に従います。                                                                                                            |
| `editorial`、`redis`             | API から Redis とデータベースへの接続を調べます。セッションストアを復旧し編集用チェックを再実行します。公開アクセスも別途確認します。                                                                                               |
| `operations`                     | API、鍵の権限、発行者の権限を確認します。401/403 なら鍵の期限と失効を調べます。                                                                                                                                                     |
| `scheduler`                      | 公開または公開終了の遅延が `SCHEDULER_LAG`（120 秒）に達しました。時計、スケジューラーのデータベース接続、ログを確認し、期限超過レコードの状態を検証します。                                                                        |
| `search`、`theme`、`meilisearch` | 検索の停止、キューが `QUEUE_LIMIT`（100 件）に到達、または最古のジョブの待ち時間が `QUEUE_AGE`（300 秒）に到達しました。Meilisearch、再検証ルート、API ログを確認し、[キューの確認とジョブの再試行](troubleshooting.md)を行います。 |
| `webhooks`                       | 直近 1 時間に最終失敗があるか、配信待ちが `WEBHOOK_LIMIT`（再試行込み 100 件）に達しました。履歴で受信先の応答を調べ、ハンドラーを復旧します。重複処理を防ぐため受信側と再送を調整します。                                          |
| `disk`                           | ボリュームの空きが `DISK_MIN_PERCENT`（10%）未満です。ファイルの増加とローテーションを調べ、容量を増やし、整理前に検証済みバックアップを確保します。                                                                                |
| `backup`                         | 検証済み外部バックアップのマーカーがない、破損、未来の日付、または `BACKUP_MAX_HOURS`（30 時間）以上前です。バックアップログ、日時、ストレージの稼働を調べ、[再エクスポートと復元の試験](recovery.md)を行います。                   |
| `test`、`alerts`                 | 両方のテスト配信を確認します。失敗時は TLS、受信先アドレス、状態ファイルへの書き込み権限、アラート経路の稼働を調べます。                                                                                                            |

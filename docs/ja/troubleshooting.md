# トラブルシューティング

導入済みバージョンまたはコミット、タイムゾーン付き時刻、影響を受けたアドレスと言語、HTTP ステータス、リクエスト ID、最後に成功した操作を記録します。共有前にログから Cookie、トークン、データベース URL、個人情報、秘密値を取り除きます。変更前に元の設定と検証済みアーカイブを保管します。

## 障害箇所を特定する

開発用チェックアウトで次を実行します。デプロイ済みならローカルのオリジンを公開 HTTPS オリジンに置き換え、公開応答をサーバー内部の API への要求と比較します。ポートが違う場合は差し替えます。

```bash
node --version
pnpm --version
python3 --version
curl -i http://127.0.0.1:8020/api/health/live
curl -i http://127.0.0.1:8020/api/health/ready
curl -i http://127.0.0.1:8020/api/health/editorial
```

```powershell
node --version
pnpm --version
py -3.12 --version
curl.exe -i http://127.0.0.1:8020/api/health/live
curl.exe -i http://127.0.0.1:8020/api/health/ready
curl.exe -i http://127.0.0.1:8020/api/health/editorial
```

| 現象 | 最初の確認項目 |
| --------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| `/api/health/live` が応答しない | ポート、API プロセス、インタープリター、導入済み依存関係、起動ログ。 |
| `/api/health/ready` が `503` を返す | データベースと認証情報、SQLite データディレクトリの書き込み権限または PostgreSQL の利用可能な接続。 |
| `/api/health/editorial` が `503` を返す | データベースが準備済みなら Redis のアドレス、認証情報、稼働状況。 |
| ローカルで成功し公開 URL で失敗 | DNS、証明書、プロキシ経路、サービスのバインド、nginx または IIS のログ。 |
| 管理画面のみ失敗 | 本番の `/admin/login`、ベースパス、信頼済み HTTPS オリジン、Redis、Cookie の処理。 |
| 検索のみ失敗 | Meilisearch とインデックス。公開用データベースの準備状態とは独立しています。 |

## 導入とビルドの失敗

- クリーンなソースディレクトリで `node install.js --check` を実行します。管理外の `core/api/.env` が報告されても残します。導入済みのローカル環境では `node start.js --check` を使います。新規導入は別ディレクトリにします。
- Node.js `>=24.24.0 <25`、pnpm `8.15.0`、Python `3.12` を使います。Python ランチャーが別の版を選ぶ場合は `MDHAPS_PYTHON` に正しい実行ファイルを設定します。既存の `.venv` が古い環境を参照している場合があるので依存関係の修復前にインタープリターを確認します。
- ロックファイルの確認に失敗したら、全 `package.json` と `pnpm-lock.yaml` が同じリリース由来か確認します。`--frozen-lockfile` は有効に保ちます。システムの一時ディレクトリ、プロジェクト、依存キャッシュの各ボリュームの空きを調べます。
- `@mdhaps/sdk` が見つからない場合はルートからワークスペースの依存関係を導入し、どちらのフロントエンドも SDK のビルド後に起動します。Windows で `Missing ActionQueueContext` が出たら対象の開発プロセスを停止し、ドライブ文字を大文字にしてリポジトリを開き直し、webpack で再起動します。古いチャンクが残る場合は停止したアプリの `.next` だけを退避して再ビルドします。

```sh
pnpm install --frozen-lockfile
pnpm --filter @mdhaps/sdk build
node start.js --check
```

## ポート競合と Redis

自分のプロセスだけを停止するか、専用シェルで異なる 3 ポートを選びます。確認と起動には同じ変数を使います。次の例はローカル起動ツールだけを変更し、Redis のポートは維持します。

```bash
export API_PORT=8040 ADMIN_PORT=3021 THEME_PORT=3020
node start.js --check && node start.js
```

```powershell
$env:API_PORT = '8040'
$env:ADMIN_PORT = '3021'
$env:THEME_PORT = '3020'
node start.js --check
if ($LASTEXITCODE -eq 0) { node start.js }
```

同梱 Redis の場合はコンテナと `PONG` 応答を確認します。外部なら管理者と設定済みの `REDIS_URL` を照合します。他のセッションやキューのデータを保護します。Redis データベース全体の消去は無関係のサイトに影響し得ます。

```sh
docker compose ps redis
docker compose up -d --wait redis
docker compose exec -T redis redis-cli ping
```

## ログイン、公開、メディア

- ログインに繰り返し失敗したら試行を止め、設定されたロック期間の終了を待ちます。既定は IP とメールの組ごとに 15 分で 5 回の失敗です。当初の管理者メールを確認します。再インストールしても既存パスワードはリセットされません。
- セッション変更後の `401` は再ログインします。`403` ではアカウントの[権限](roles.md)、正確なブラウザーオリジン、本番 HTTPS 設定を調べます。本番画面だけ失敗する場合はビルド時と実行時の `ADMIN_BASE_PATH=/admin` を確認します。`NEXT_PUBLIC_API_URL` 変更後は再ビルドします。
- サイト、Studio、管理画面では、選択内容の送信中に通信が途切れた場合に限り、プロフィールを再取得します。保存済みの場合やアカウントが切り替わった場合は再送しません。元の値が変わっていなければ、当初のタイムアウトまでに一度だけ条件付きで再送できます。
- テーマや言語を保存できなかった場合は、アカウントと現在の設定を確認してください。管理画面のヘッダーからも手動で再試行できます。この仕組みはフォーム送信、アクセス解析、公開の `POST` リクエストには適用されません。
- ページが古い場合は公開と言語の状態から確認します。`THEME_REVALIDATE_URL`、共有 `REVALIDATE_SECRET`、使用中のテーマを照合します。再検証なしの Studio では `THEME_RUNTIME_URL` を確認します。失敗した操作の再試行前に管理画面で保留ジョブを確認します。
- アップロードが `404` を返す場合は `UPLOADS_DIR` と `/uploads/` のプロキシ割り当てを比較します。旧構成なら API 環境で `python scripts/migrate_uploads.py --dry-run` を実行して確認します。ファイルを移す前に計画を確認し、バックアップを取ります。
- プラグインフックで保存できない場合は plugin-host ログ、`PLUGIN_HOST_SECRET` の一致、`plugins/approved.json` の承認版を確認します。コード変更後はサービスを再起動し、管理画面でレジストリを同期します。
- Windows で `SameSite=Strict` を確認するには、`pnpm exec playwright install webkit` でプロジェクト指定の Playwright に対応するブラウザーをインストールし、プロジェクトのルートで `node tests/compatibility/browser_cookie_check.mjs webkit` を実行します。別のサイトから移動したときに受信する Cookie をローカルサーバーで確認できます。
- ブラウザーがエクスポートファイルを読み込めない場合は、アクセス権を確認してファイルを選び直してください。`NotFoundError` が起きると、管理画面は 80 ミリ秒後に一度だけローカルで再読み込みを試みます。読み込みと UTF-8 の検証が終わるまでファイルは送信されません。読み込み中にページを離れるとプレビューが取り消されます。
- プロキシ経由で Default のプレビューが `HTTP 500` を返す場合は、HTTPS 接続がプロキシで終端し、その先でテーマサーバーのプロトコルを使っていることを確認してください。テーマを再ビルドして再起動し、ログでは `preview_token` をマスクしてください。
- 下書きの公開 URL が返す `404` はキャッシュに残さないでください。公開を取り消した後も、キャッシュの無効化が完了するまでは以前の公開内容が表示される場合があります。`/api/health/operations` でテーマのキューを確認し、ログアウトした状態で URL を開いてください。

## サービスとスキーマを確認する

以下の例は既定のサービスディレクトリを使います。コマンドで現在のリビジョンを読み、リリースの最新マイグレーションと比較します。移行前に[標準更新](production.md)を計画し、[復元](recovery.md)の準備をします。データベースを手動で更新済みとして記録しないでください。

```bash
cd /var/www/mdhaps/core/api
sudo venv/bin/python -m alembic current
sudo venv/bin/python -m alembic heads
sudo journalctl -u mdhaps-api -u mdhaps-plugins -n 80 --no-pager
sudo systemctl status mdhaps-backup.timer --no-pager
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
.\venv\Scripts\python.exe -m alembic current
.\venv\Scripts\python.exe -m alembic heads
Get-Content -LiteralPath 'C:\Sites\mdhaps\logs\mdhaps-api.log' -Tail 80
Get-ScheduledTaskInfo -TaskName 'MDHAPS backup'
```

負荷時に `503` が続くなら `/api/health/operations/pool` を `operations:read` 権限で確認します。待機接続、タイムアウト、全プロセスのデータベース接続枠を調べます。大規模なカタログの初回 [SEO 監査](seo.md)は数分かかることがあります。強制更新前に進捗を確認します。検索エラーではインデックス再構築前に[検索設定](search.md)を調べます。

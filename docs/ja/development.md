# 開発とテスト

## プロジェクトの構成

| パス | 変更箇所 |
| -------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| `core/api/app` | FastAPI。ルート登録は `api/routes.py`、業務ロジックは `services`、モデルとクエリは `db` |
| `core/api/alembic/versions` | SQLite と PostgreSQL の順序付きマイグレーション |
| `core/admin` | 編集画面、Next.js ページ、翻訳、セッションクライアント |
| `themes/default`、`themes/studio` | コンテンツモデルを共有する 2 つの公開用テーマ |
| `core/plugin-host`、`examples/plugins` | 拡張サービスと JavaScript、Python のプラグイン例 |
| `packages` | SDK、ブロック、フォーム、外観設定、テーマツール、プラグイン、プロジェクト生成ツール |
| `tests`、`core/api/tests` | E2E シナリオ、セキュリティ、負荷、互換性、API テスト |
| `deploy`、`infra` | インストール、更新、復元、監視、プロキシ設定 |
| `tools`、`docs` | 自動生成リファレンス、マニュアルの翻訳、クレジット、リリース |

## 開発環境の準備

貢献には Git クローンを使います。Node.js 24（24.24.0 以降）、pnpm 8.15.0、Python 3.12 を導入します。ローカルログインには Redis が必要です。[インストールガイド](installation.md)に従い Docker Compose または別の Redis を用意します。Windows では `D:\Projects\MDHAPS-CMS` のようにドライブ文字を大文字にして開きます。大小文字が混在すると Next.js のモジュールが重複して読み込まれる場合があります。

```sh
git clone https://github.com/spbmolot/MDHAPS-CMS.git
cd MDHAPS-CMS
git switch -c feature/editor-preview
node install.js --check
node install.js
pnpm exec husky
```

インストーラーは SDK をビルドし `.venv` を作成して API を設定します。Python を使う各端末でその環境を有効にします。Linux は次を実行します。

```bash
source .venv/bin/activate
```

PowerShell では Windows 用の有効化コマンドを使います。

```powershell
.\.venv\Scripts\Activate.ps1
```

ルートからテスト用依存関係を導入し、ポートの空きを調べてアプリを起動します。

```sh
python -m pip install -r core/api/requirements-dev.txt
node start.js --check
node start.js
```

[管理画面](http://127.0.0.1:3011)、[既定テーマ](http://127.0.0.1:3010)または [Studio](http://127.0.0.1:3012) と[編集サービスの準備状態](http://127.0.0.1:8020/api/health/editorial)を確認します。起動ツールは API と webpack を使った 2 つの Next.js アプリを起動します。テーマは `config/theme-settings.json` に従います。Python コード変更後はプロセスを再起動します。`Ctrl+C` でアプリを停止します。Redis は別に稼働します。追加サービスは[検索](search.md)と[プラグイン](plugins.md)を参照します。

## 機能を変更する

1. 問題を再現するテストから始めます。API の変更では権限の有無、不正入力、再試行を確認します。エディターでは 2 タブからの同時保存と言語切り替えを考慮します。
2. 権限チェック付きで FastAPI ルートを登録します。管理画面では `apiFetch`（`core/admin/lib/api.ts` 内）を使います。このクライアントは Cookie 送信とセッション更新を行います。コンテンツ変更と同じトランザクションで同期ジョブをキューに入れます。
3. 共有モデルの変更は SDK、両テーマ、サンプルに反映します。存在しないページに直接アクセスし実際に HTTP 404 が返ることを確認します。新しい操作部品は長いラベル、モバイル表示、キーボード操作、アラビア語の文字方向を確認します。
4. マニュアルの全公開言語を一緒に更新します。API ルートや設定を変えたら `pnpm docs:reference` を実行します。新規依存関係は[ライセンスガイド](licensing.md)で許諾条件と表記を確認します。言語の追加は[ローカライズ](localization.md)を参照します。

## マイグレーション

専用の開発データベースを使います。モデル変更前に現行リビジョンの空データベースを作ります。変更後に `core/api` から次を実行し、例の移行タイトルを差し替えます。適用前に生成ファイル、データ変換、ダウングレードを確認します。

```sh
alembic revision --autogenerate -m "add editorial preview"
```

列の変更には `op.batch_alter_table` を使います。PostgreSQL 固有のインデックスは方言で分岐します。アップグレードとダウングレードの両方を保守し、エンジンごとに別の `DATABASE_URL` を使って検証を繰り返します。リビジョンの生成は一度だけです。

```sh
alembic upgrade head
alembic check
python -m pytest tests/test_migrations.py -q
```

## プルリクエスト前の確認

ビルド前にローカル起動ツールを停止します。開発とビルドのプロセスが `.next` に同時に書き込むと出力が壊れることがあります。リポジトリのルートから次を確認します。

```sh
pnpm lint
pnpm type-check
pnpm test
pnpm build
pnpm test:installer
pnpm test:docs
pnpm test:release
pnpm docs:check
pnpm docs:build
python tools/reference.py --check
python tools/credits/generate.py --check
python -m unittest discover -s tools/credits
python -m pytest tests/security -q
```

`core/api` から API テストを実行します。個別の変更の調査にはテストファイルのパスを指定できます。

```sh
python -m ruff check app scripts tests --select E9,F63,F7,F82
python -m pytest -q -rs
```

**警告。** テストは既定で一時 SQLite を使います。`MDHAPS_TEST_DATABASE_URL` を設定するとフィクスチャが指定データベースのテーブルを削除して再作成できます。`MEILISEARCH_TEST_URL` を使うテストはテストインデックスを消去します。`CLICKHOUSE_TEST_HOST` はテストデータベースの作成と削除を許可した専用インスタンスを使います。結果の要約でスキップされた統合テストを確認します。

ブラウザーテストはコンテンツを作成し設定を変えます。`e2e` ジョブを [CI](../../.github/workflows/ci.yml) で確認し、専用のデータベース、アップロード先、設定、Redis、Meilisearch、ClickHouse を用意します。テスト管理者を作成し `E2E_ADMIN_EMAIL` と `E2E_ADMIN_PASSWORD` を設定します。アプリのポートを空けます。ローカル Playwright は稼働中のプロセスを再利用する場合があります。ルートから次を実行します。

```sh
pnpm exec playwright install chromium
pnpm test:e2e
```

## CI の診断と変更の提出

- 依存関係の導入が止まったら pnpm のバージョンと `pnpm-lock.yaml` がマニフェストに合うか確認します。意図的な変更後はその pnpm でロックファイルを更新し Git の差分を見ます。
- ローカルで成功し CI で失敗するならインポートパスの大小文字を確認し、新しいクローンで導入します。古いビルドが依存関係の不足を隠すことがあります。
- ブラウザーテスト失敗時は CI の要約からファイルと行を特定します。ローカルで再現し最初に失敗した要求を調べます。Playwright トレース、スクリーンショット、セッションデータは非公開にします。ログイン失敗時は Redis と API 設定内の正確な管理画面オリジンを確認します。
- 提出前に `git diff --cached` と `git diff --cached --check` を確認します。秘密値、バックアップ、実ログ、データベース、顧客のアップロードは除きます。Conventional Commits に従います（例 `fix(admin): keep the preview language`）。スコープ規則は `.commitlintrc.json` にあります。
- `master` に対してプルリクエストを開きます。問題、結果、確認内容、切り戻し手順を説明します。UI 変更には個人情報を除いたスクリーンショットを付けます。公開パッケージには `pnpm changeset` で変更内容を添えます。[貢献ガイド](contributing.md)と[リリース](releases.md)を参照します。

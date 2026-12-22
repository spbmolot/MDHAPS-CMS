# 検索とインデックス作成

## キーワード検索を有効にする

`SEARCH_ENABLED=false` の場合、検索要求に対して API は 503 を返します。サービスの死活監視と新しいインデックス作成ジョブの追加を停止し、既存のジョブを一時停止します。検索が有効な状態で Meilisearch に障害が起きると、監視システムが通知し、変更はキューに蓄積されます。プロジェクトのルートでローカルコンテナを起動し、稼働状況を確認します。

```sh
docker compose up -d meilisearch
curl http://127.0.0.1:7710/health
```

ホスト上の API では `core/api/.env` に次の設定を追加しプロセスを再起動します。ローカルの Compose はループバックのポートだけを公開します。サーバーでは Meilisearch の認証を設定し、対応する `MEILISEARCH_MASTER_KEY` はサーバーだけに渡してブラウザーからの直接アクセスを遮断します。サイトごとに検索インスタンスを分けます。

```dotenv
SEARCH_ENABLED=true
MEILISEARCH_URL=http://127.0.0.1:7710
MEILISEARCH_REINDEX_TIMEOUT_SECONDS=300
```

既存コンテンツは `core/api` から有効な Python 環境で全件再構築します。稼働中の API と同じデータベースと検索設定を使います。先に対象ホストと一時インデックス用の空き容量を確認します。

```sh
python scripts/reindex_search.py
```

ブログ投稿など 1 種類だけなら全件用コマンドを `python scripts/reindex_search.py --type post` に変えます。別のインデックスを作り、処理に成功してから切り替えます。同一サイトで再構築を同時に行わないでください。キューが混雑していたら設定で確認し、実行中のタスクの終了を待ちます。

## 結果を確認する

タイプと言語の組ごとに専用のインデックスがあります。既定言語は原文を使います。他言語の公開結果に出すには原文と翻訳の両方を公開します。翻訳待ちでも既定言語で原文を検索できます。`locale` がなければ現在の既定言語を使うので、設定済みか確認します。

タイトルに garden を含む `post` を公開します。英語を有効にし、既定でなければ英訳を公開します。編集者セッションを使わずに要求します。Windows では例に `curl.exe` を使えます。

```sh
curl "http://127.0.0.1:8020/api/search?q=garden&locale=en&content_type=post&limit=10&offset=0"
curl "http://127.0.0.1:8020/api/search/suggest?q=gard&locale=en&limit=5"
```

- `hits` と公開済みのレコードを比べます。公開 API は一致した項目をデータベースと照合します。古い結果は索引が追いつくまで一時的に消えることがあります。下書き権限のある編集者には異なる結果が見える場合があります。
- `limit` に 1～100 件を指定し、`offset` で開始位置を選びます。`total` は概算です。既定では索引ごとに 1,000 件までなので検索応答はカタログの全件集計に不向きです。
- `processing_time_ms` は検索の処理時間です。利用者から見た遅延は HTTP 要求全体で測ります。頻繁に結果が 0 件になる検索を[アクセス解析](analytics.md)で調べます。

## ハイブリッド検索とベクトル検索

既定はキーワード検索です。意味検索と比較するには Compose の Meilisearch 1.13.3 とローカルの Ollama で別の実験環境を用意します。モデルは Ollama の稼働マシンにダウンロードします。

```sh
ollama pull bge-m3
```

次の例は Docker Desktop とホスト上の Ollama を想定しています。Meilisearch から到達可能なアドレスを使い、Linux ならコンテナの内部ネットワークも利用できます。モデルサービスへの接続を確認し、API を再起動して索引を再構築します。大量の文書のベクトル生成には時間がかかります。

```dotenv
SEARCH_SEMANTIC_ENABLED=true
SEARCH_SEMANTIC_PROVIDER=ollama
SEARCH_SEMANTIC_OLLAMA_URL=http://host.docker.internal:11434
SEARCH_SEMANTIC_MODEL=bge-m3
SEARCH_SEMANTIC_EMBEDDER=default
```

1 つの `content_type` と言語で同じクエリを `semantic_ratio` を変えて比較します。0 はキーワードのみ、1 は意味検索、中間値は併用です。正の値の場合は索引が 1 つである必要があります。

```sh
curl "http://127.0.0.1:8020/api/search?q=courtyard&locale=en&content_type=post&semantic_ratio=0.5"
```

互換の埋め込み API には `SEARCH_SEMANTIC_PROVIDER=openai` と `SEARCH_SEMANTIC_OPENAI_BASE_URL`、必要に応じて `SEARCH_SEMANTIC_OPENAI_API_KEY` を設定します。提供元が扱うモデルを選び、次元数が正確に分かるときだけ `SEARCH_SEMANTIC_DIMENSIONS` を設定します。**提供元には下書きも含む索引対象の文書本文と検索クエリが送信されます。** 有効化前に共有可能か確認します。外部接続は HTTPS を使い、鍵と検索サービスのバックアップへのアクセスを制限します。

## 2 サイトで試験する

Docker と Python 3.12 のある隔離マシンで `core/api` から別環境を作成します。一時的なモデル処理サービスにはコンテナからネットワーク経由で接続できます。この PowerShell 例はモデルと結果をリポジトリ外に置きます。実行ごとに新しい出力ファイルを使います。対照データでは架空の 2 サイトの英語とロシア語のクエリをローカル CPU モデル `multilingual-e5-small` で試します。独立した実験なので本番変更前に自分のモデルとデータでも評価します。

```powershell
$run = Join-Path $env:TEMP ("mdhaps-pilot-" + [guid]::NewGuid())
python -m venv "$run/venv"
$py = "$run/venv/Scripts/python.exe"
& $py -m pip install -r requirements.txt -r scripts/pilot/requirements.txt
& $py -m scripts.pilot models --models "$run/models"
& $py -m scripts.pilot compare-search --models "$run/models" --ratio 0.5 --repeats 3 --out "$run/search.json"
```

独自データでは[雑誌](../../core/api/scripts/pilot/corpora/journal.json)と[サービスカタログ](../../core/api/scripts/pilot/corpora/studio.json)の例に従い最低 2 ファイル用意します。個人情報を除き `source` を `pilot` に設定し、一意のサイトコードと各クエリの関連文書を列挙します。`--data` でパスを渡します。上位 5 件に関連結果のあるクエリの割合（`hit_at_5`）と遅延 `p95_ms` をサイト別、言語別に比較します。適切な回答がないものは別途調べます。

## トラブルシューティング

- 400 は有効な言語、タイプのシステム名、意味検索の有効化を調べます。422 はパラメーターの範囲を確認し、空でないクエリを渡します。
- 503 は Meilisearch のアドレスと鍵、モデルの稼働状況、API ログを調べます。検索サービス起動後の API の再接続試行は 30 秒以上の間隔です。
- 空の結果は公開状態と[翻訳](translations.md)、続いて同期を確認します。過去のデータを取り込んだら索引を再構築します。モデル変更後に時間がかかる場合は `MEILISEARCH_REINDEX_TIMEOUT_SECONDS` を延ばす前に負荷とタスクログを確認します。

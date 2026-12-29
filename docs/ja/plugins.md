# プラグインの開発とデプロイ

## 2 つの例から始める

独立した `core/plugin-host` プロセスが JavaScript と Python のモジュールを読み込み API からの要求を処理します。モジュールはサービスアカウントの権限で動きます。サービス起動前にソースと依存関係を確認します。標準の `post` タイプを持つテストサイトを使います。

1. ルートで依存関係を導入し Python 環境を有効にします。非公開の端末で次の例などを使い、実験用にランダムな `PLUGIN_HOST_SECRET` を生成します。結果を両プロセスの環境から渡します。秘密値をコミットやログに残さないでください。

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

2. API の環境で `PLUGIN_HOST_URL=http://127.0.0.1:8030` を設定します。両方を設定したら API を再起動します。プラグインを使わない場合はどちらも未設定にします。[設定](configuration.md)を参照します。
3. 確認済みの 2 例には新規ディレクトリを使います。この端末で `PLUGIN_HOST_SECRET` を設定後、ルートから次の PowerShell コマンドを実行します。再実行時も未使用のディレクトリを選びます。

```powershell
pnpm turbo run build --filter=@mdhaps/plugin-host
$lab = New-Item -ItemType Directory -Path ./plugin-lab
Copy-Item -Recurse examples/plugins/seo,examples/plugins/reading-time -Destination $lab.FullName
$env:PLUGINS_DIR = $lab.FullName
$env:PLUGIN_PYTHON = (Get-Command python).Source
$env:MDHAPS_API_URL = 'http://127.0.0.1:8020/api'
$env:NODE_ENV = 'development'
node core/plugin-host/dist/index.js
```

4. 別端末で `GET http://127.0.0.1:8030/health` を確認します。管理者としてプラグイン画面でサーバーとの同期を選び、`seo` と `reading-time` を有効にします。管理画面を再読み込みして機能一覧を更新します。ファイル変更のたびにサービスの再起動と同期を行います。

## 結果を確認する

- タイトルと `body` に 1 段落の文章を入れ、`meta_title` と `meta_description` を空にして下書きを保存します。SEO プラグインは空欄を埋め、手入力の文章は維持します。`siteUrl` を設定後、CMS API から `GET /api/ext/seo/sitemap.xml` を要求して下書きのアドレスがないことを確認します。
- Python の例は `meta.reading_minutes` に書き込みます。`maxWords` を小さな正の値にして長い記事を保存します。検証エラーが出て旧版が変わらないことを確認し、制限をゼロに戻します。
- 見積もりエンドポイントには編集者のセッションが必要です。Bash で `MDHAPS_TOKEN` に [API ガイド](api.md)の手順で取得したユーザーのアクセストークンを設定します。既定速度では 3 語、1 分になります。

```bash
curl -fsS http://127.0.0.1:8020/api/ext/reading-time/estimate \
  -H "Authorization: Bearer $MDHAPS_TOKEN" \
  -H "Content-Type: application/json" -d '{"text":"One two three"}'
```

## サンプル一覧

`examples/plugins` ディレクトリには、下の表に示す確認済みのサンプルがあります。各フォルダーには、インストール手順、設定、制限を説明する `README.md` があります。必要なフォルダーを `PLUGINS_DIR` にコピーし、上記の手順でサービスを再起動して同期し、プラグインを有効にします。エディターとメディアライブラリのボタンは、管理画面を再読み込みすると表示され、編集者の権限が必要です。Python のサンプルは `PLUGIN_PYTHON` のインタープリターで実行されます。

| プラグイン          | 実行環境   | 動作する場所                                             | 機能                                                                                                                                         |
| ------------------- | ---------- | -------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- |
| `ai-assistant`      | JavaScript | コンテンツエディター、翻訳エディター、メディアライブラリ | Ollama または OpenAI 互換 API を使って、翻訳、書き換え、SEO と Open Graph のテキスト、画像の説明を提案します。結果は人が確認して保存します。 |
| `atom`              | JavaScript | `GET /api/ext/atom/feed.xml`                             | 公開済みの最新 20 件の投稿を含む Atom 1.0 フィードを配信します。                                                                             |
| `brand-dictionary`  | JavaScript | コンテンツエディター                                     | 下書きを変更せずに、推奨されるブランド用語と本文を照合します。                                                                               |
| `image-palette`     | JavaScript | メディアライブラリ                                       | 画像で最も多い 2 色を見つけ、HEX コードとしてコピーします。                                                                                  |
| `indexnow`          | JavaScript | 公開、更新、公開取り消しの後                             | 変更された投稿のアドレスを IndexNow で検索エンジンに通知します。                                                                             |
| `json-feed`         | JavaScript | `GET /api/ext/json-feed/feed.json`                       | 公開済みの最新 20 件の投稿を含む JSON Feed 1.1 フィードを配信します。                                                                        |
| `json-ld`           | JavaScript | `GET /api/ext/json-ld/post/:slug`                        | 公開済みの投稿 1 件について、schema.org Article のマークアップ（見出し、日付、著者、画像）を JSON-LD で配信します。                          |
| `markdown-export`   | Python     | コンテンツエディター                                     | 変更を保存せずに、現在の記事を Markdown でダウンロードします。                                                                               |
| `photo-redaction`   | JavaScript | メディアライブラリ                                       | 新しい PNG コピー上で、選択した領域を不透明な黒い長方形で覆います。                                                                          |
| `photo-studio`      | JavaScript | メディアライブラリ                                       | メディアライブラリに 16:9 のカバー、正方形のサムネイル、WebP コピーを作成します。                                                            |
| `reading-time`      | Python     | 保存時、`POST /api/ext/reading-time/estimate`            | 投稿に `meta.reading_minutes` を書き込み、単語数の上限を適用できます。                                                                       |
| `rss`               | JavaScript | `GET /api/ext/rss/feed.xml`                              | 公開済みの最新 20 件の投稿を含む RSS 2.0 フィードを配信します。                                                                              |
| `seo`               | JavaScript | 保存時、`GET /api/ext/seo/sitemap.xml`                   | 投稿の空の `meta_title` と `meta_description` を埋め、サイトマップを配信します。                                                             |
| `text-stats`        | JavaScript | コンテンツエディター                                     | 下書きを変更せずに、各テキストフィールドの単語数または文字数を数えます。                                                                     |
| `translation-check` | Python     | 翻訳エディター                                           | 翻訳された各フィールドで欠けている数値とプレースホルダーを見つけます。                                                                       |
| `typographer`       | Python     | コンテンツエディター                                     | 元のテキストを編集せずに、ロシア語の引用符とダッシュをプレビューします。                                                                     |
| `utm-builder`       | JavaScript | コンテンツエディター                                     | 下書きを変更せずに、UTM タグ付きのキャンペーンリンクを作成します。                                                                           |
| `watermark`         | JavaScript | メディアライブラリ                                       | 署名入りの WebP コピーをメディアライブラリに保存し、元のファイルは変更しません。                                                             |

## プラグインを書く

JavaScript のひな型には対話型ジェネレーターを使います。現在の作業ディレクトリに新しいディレクトリを作成します。確認後 `PLUGINS_DIR` にコピーします。型は `packages/plugin-api`、実装は `examples/plugins/seo` を参照します。

```bash
pnpm --filter create-cms-plugin build
node packages/create-cms-plugin/dist/index.js
```

Python では `title-check` フォルダーに次の 2 ファイルを置きます。フォルダー名は `slug` と一致させます。依存関係が導入済みのインタープリターを選びます。

`plugin.json`

```json
{
  "name": "Title check",
  "slug": "title-check",
  "version": "1.0.0",
  "runtime": "python",
  "main": "index.py"
}
```

`index.py`

```python
def check(draft, ctx):
    title = draft["fields"].get("title") or ""
    if draft["contentType"] == "post" and len(title.strip()) < 3:
        ctx.reject("A longer title is required.")

hooks = {"content.beforeSave": check}
```

2 文字のタイトルと長いタイトルを試します。最初の保存は `422` で失敗するはずです。保存前フックは `fields` と `meta` の置換値を返せます。無関係な値は維持します。`slug` と `status` は API が管理します。保存トランザクション内で動くので短時間で終えます。コミット後の独立した連携には [Webhook](api.md) を使います。

## パッケージ化とバージョンの承認

1. 検証時にモジュールが実行されるのでパッケージ化前にソースを確認します。既定では `examples/plugins` を使い、別の親ディレクトリは `--source` で指定します。追加スクリプトやデータは `releaseFiles` に明記します。認証情報はアーカイブに含めません。

```bash
python core/plugin-host/package_plugin.py plugin-reading-time-v1.0.0
python core/plugin-host/test_package.py
```

2. 署名済み GitHub リリースは展開前にチェックサム、発行者、ワークフローの識別情報を検証します。信頼するリポジトリとバージョンに置き換え、取得した 3 ファイルのある場所で実行します。

```bash
repo=spbmolot/MDHAPS-CMS
tag=plugin-reading-time-v1.0.0
sha256sum -c "$tag.zip.sha256"
cosign verify-blob --bundle "$tag.zip.bundle" \
  --certificate-identity "https://github.com/$repo/.github/workflows/plugin-release.yml@refs/tags/$tag" \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com "$tag.zip"
```

3. サービスを停止し検証済みのフォルダーをコピーします。`NODE_ENV=production` の場合は `PLUGINS_DIR/approved.json` に承認したバージョンを厳密に列挙します。確認済みのものだけにします。空配列で全プラグインが無効になります。識別子とバージョンを照合するので書き込みはデプロイ用アカウントに限定します。

```json
[{ "slug": "reading-time", "version": "1.0.0" }]
```

4. 再起動、同期、有効化の後、公開前に下書きで試します。必須チェックが実行できないと保存時に `503` が返る場合があります。サービスログ、承認版、共有シークレット、インタープリターを確認します。切り戻す際は旧ディレクトリと承認一覧を一緒に復元し、再起動と同期をやり直します。

## テーマと拡張機能の互換性

公開前にマニフェスト全体を `POST /api/themes/check-compatibility` または `POST /api/plugins/check-compatibility` に送ります。バージョンと機能が返ります。`409 extension_incompatible` の場合は要件を修正するか、対応するビルドを選んでください。以下はテーマとプラグインの要件例です。

```json
{
  "requires": {
    "cms": ">=1.8.0 <2.0.0",
    "api": ">=1.8.0 <2.0.0",
    "sdk": ">=1.0.0 <2.0.0",
    "capabilities": ["content", "i18n", "forms", "previewRoutes"]
  }
}
```

```json
{
  "requires": {
    "cms": ">=1.8.0 <2.0.0",
    "api": ">=1.8.0 <2.0.0",
    "pluginApi": ">=1.2.0 <2.0.0",
    "capabilities": ["hooks", "python"]
  }
}
```

安定版 `x.y.z` を使います。演算子は `=`、`>`、`>=`、`<`、`<=`、`^`、`~` に対応します。空白区切りの条件をすべて満たす必要があります。種類別の一覧から必要な機能だけを宣言します。

```text
theme   content i18n pageBlocks forms previewRoutes menus
plugin  hooks routes adminActions contentTypes fields python settings
```

従来の `requires` のないマニフェストや `mdhapsVersion` と `requires.mdhaps` は引き続き読み込めます。更新時は制約を `requires.cms` に移し、確認した範囲を加え、プラグインのバージョンを上げて `approved.json` を更新します。本番公開前にテスト環境で同期と下書き保存を確認します。

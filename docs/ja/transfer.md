# インポートとサンドボックス

## エクスポートファイルを準備する

サイトをバックアップし、`init_db.py` を実行してマイグレーション `028` を適用します。`content:write` 権限で `/transfer` を開きます。UTF-8 を使用してください。1 回のアップロード全体の上限は 8 MiB、スキップ対象を含む元のレコード 1,000 件、各フィールド 120,000 文字です。大きなファイルは日付または API のページごとに分割します。`migration: true` を指定しない従来の API の上限は 2 MiB、200 件です。

共有できるコンテンツだけを書き出し、アップロード前に機密情報と個人情報を取り除きます。ウィザードは構造から形式を判別し、非公開、パスワード保護、システム用と判別できた項目をスキップします。複数形式の混在や XML の DTD と実体宣言は避けてください。新しいサンプルは `examples/migration/` にあります。

| 移行元 | 保存する内容 | サンプル |
| --- | --- | --- |
| [WordPress WXR](https://wordpress.org/documentation/article/tools-export-screen/) | 「ツール → エクスポート」で投稿または固定ページを選択し、XML で保存します。 | `examples/studio/wordpress-demo.xml` |
| WordPress REST [posts](https://developer.wordpress.org/rest-api/reference/posts/) / [pages](https://developer.wordpress.org/rest-api/reference/pages/) | `type`、`link`、`title.rendered`、`content.rendered` を含む JSON レスポンスを保存します。 | `wordpress-rest.json` |
| [Ghost](https://ghost.org/help/exports/) · [JSON](https://docs.ghost.org/migration/custom) | `data.posts` または `db[0].data.posts` を使います。HTML が優先されます。Lexical、Mobiledoc、テキストは簡略化されるため、カードの欠落を確認します。 | `ghost.json` |
| [Drupal JSON:API](https://www.drupal.org/docs/core-modules-and-themes/core-modules/jsonapi-module/fetching-resources-get) | `node--article` または `node--page` の `data` を `attributes.body` と `path.alias` を含めて保存します。処理済みの本文を優先します。 | `drupal.json` |
| [Joomla Web Services](https://manual.joomla.org/docs/next/web-services-api/) | `/api/index.php/v1/content/articles` の `data` を使い、`attributes.text` または `introtext` と `fulltext` の両方を含めます。公開記事のみを選びます。 | `joomla.json` |
| [JSON Feed](https://www.jsonfeed.org/version/1.1/) / [RSS 2.0](https://www.rssboard.org/rss-specification) / [Atom](https://www.rfc-editor.org/rfc/rfc4287.html) | `content_html` または `content_text` を含む `items`、RSS の `content:encoded` を含む `item`、Atom の `content` を含む `entry` を使います。本文がなく要約だけの項目と自動生成されたタイトルを確認します。 | `jsonfeed.json` / `rss.xml` / `atom.xml` |
| CSV / JSON | `title` と、`body` または `content` を指定します。ヘッダー付き CSV、JSON 配列、`items` を含むオブジェクトが使えます。可能であれば旧 `url` を含めます。 | ↓ |

```csv
type,slug,title,body,excerpt
post,summer,Summer,"<p>Our garden is open.</p>",News
page,services,Services,What we do,
```

```json
[{ "type": "page", "slug": "team", "fields": { "title": "Team", "body": "About us" } }]
```

## コマンドラインで WordPress をエクスポートする（任意）

`core/api` で例のアドレスを公開サイトのルート URL に置き換えて実行します。対象はポート 443 の HTTPS で取得できるパスワードなしの公開投稿と固定ページです。ログイン、プロキシ、リダイレクトには対応しません。

```sh
python -m scripts.export_wordpress https://example.org/blog --output ./wp-export --media
```

中断時は同じコマンドに `--resume` を追加して再実行します。条件やデータを変える場合は新しいフォルダーを使います。種類は `--types posts pages`、UTC 期間は `--after 2024-01-01 --before 2025-01-01`、上限は `--limit 500` のように指定できます。詳細は `--help` を参照してください。コンテンツには同じ実行で生成された `part-*.json` を 1 つまたは複数選択できます。ウィザードが番号順に結合します。選択全体の上限は 8 MiB、1,000 件です。

`--media` を指定すると、同じサイトの `wp-content/uploads` から `img src` と `featured_media` の JPEG、PNG、WebP、GIF 画像を保存できます。1 ファイルの上限は 8 MiB、2,500 万画素です。`--media-limit` で URL 数を 1～1,000 に設定できます。`media-map.json` と `media/` は同じフォルダーに保管します。

## 確認してインポートする

1. クリーニング後の HTML、警告、必須フィールドを確認します。タイトルと本文は空にできません。スクリプト、未対応のマークアップ、危険なリンクは削除されます。
2. キリル文字の翻字と予約済みのアドレスを確認します。重複時は空いている名前を選びます。既存のコンテンツは上書きされません。
3. インポート済みの項目は名前を変更してもスキップされます。WordPress の WXR と CLI によるエクスポートでは、サイトのアドレスとレコード ID の両方がある場合にこの組み合わせを固定キーとして使います。それ以外では旧絶対 URL で照合し、存在しない場合は内容のフィンガープリントを使います。`changed` の付いた版は手動で比較します。
4. 対応する画像をコピーする場合はエクスポートフォルダー全体を別途選び、`media:write:own` 権限でアップロードを確定します。サーバーは外部 URL を取得しません。インポートをキャンセルしても、アップロード済みファイルは共有メディアライブラリに残ります。
5. 選んだ項目を 50 件ずつ下書きとしてインポートします。移行先に変更があれば再度プレビューします。Default では選択中とインポート済みのコンテンツへの URL リンクが、投稿は `/blog/slug`、ページは `/slug` に変換されます。その他のリンクは手動で確認します。
6. URL レポートを CSV または JSON でダウンロードします。下書きを確認して別途公開してから、リダイレクトを設定します。独自テーマと Studio は個別に確認します。Studio のページには `blocks` が必要で、ブログ機能はありません。

ファイル、ユーザー、テーマ、コメント、翻訳、設定は自動で移行されません。別途移行を計画してください。

## 選んだ変更を事前確認する

`/sandbox` で 1–1,000 件に絞ります。コピーを作成し、項目やブロックを編集して変更パスを比較し、プレビューします。連携する Studio のサービスには本番データが反映される場合があります。コピーの対象は選択したコンテンツに限られ、サーバー全体のバックアップには使えません。

変更を承認して移行先のアドレスを確認し、`content:publish` 権限で選択分だけ適用します。公開済みのものはサイトに反映され、下書きはそのまま残ります。現行版との競合を解消して再試行します。サンドボックスを削除しても適用済みの変更は戻りません。[改訂履歴](content.md)で戻します。

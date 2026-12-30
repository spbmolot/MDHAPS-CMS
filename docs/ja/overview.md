# MDHAPS の概要

**`1.9.1` はまだ公開されていません。隔離されたテスト用コピーだけで使用してください。更新前に以前のコードを保存し、データをバックアップして、元に戻せることを確認します。**

[MIT](../../LICENSE) · [GitHub](https://github.com/spbmolot/MDHAPS-CMS)

**Molotilo Digital Headless CMS** は FastAPI のコンテンツ API、Next.js の編集環境、Default と Studio の 2 テーマを組み合わせています。単一のメディアを運営したり、顧客ごとに分けた環境を管理したりできます。

[マニュアルを読む](README.md) · [サーバーへのインストール](production.md) · [リリースアーカイブ](releases.md) · [第三者の権利に関する表示](../../THIRD_PARTY_NOTICES.md)

## ローカルで実行する

Node.js 24.24.0、pnpm 8.15.0、Python 3.12 と、Redis 用に Compose を備えた Docker を使います。Windows ではドライブ文字が大文字のパスで PowerShell を開きます。 ローカルのアーカイブのチェックサムを確かめ、新しいディレクトリに展開します。親ディレクトリから開始し、`package.json` に `1.9.1` と表示されることを確認してください。

```sh
cd mdhaps-1.9.1
node -p "require('./package.json').version"
node install.js --check
node install.js
node start.js --check
node start.js
```

求められたら自分の管理者メールアドレスとパスワードを入力します。インストーラーは Python 環境を作成し、ワークスペースのロックファイルからパッケージを導入し、ローカル設定とデータベース移行を行います。`node install.js --yes`、既存の Redis、PostgreSQL を使う場合は[自動化ガイド](installation.md)を参照します。秘密値は Git に入れないでください。

| サービス           | ローカルアドレス                                   |
| ------------------ | -------------------------------------------------- |
| 管理画面           | [http://127.0.0.1:3011](http://127.0.0.1:3011)     |
| 既定テーマ         | [http://127.0.0.1:3010](http://127.0.0.1:3010)     |
| API の稼働状態     | [ヘルスチェック](http://127.0.0.1:8020/api/health) |
| 開発時の対話型 API | [OpenAPI](http://127.0.0.1:8020/docs)              |

## 最初の作業

- [最初のページを公開](first-site.md)し、[ビジュアルエディター](visual-editor.md)でレイアウトを作り、[翻訳](translations.md)を確認します。
- [フォーム](forms.md)、[検索](search.md)、[アクセス解析](analytics.md)を追加します。検索には Meilisearch、解析には ClickHouse が必要です。
- [リンクと SEO](seo.md) を調べ、[コンテンツを移行](transfer.md)し、[顧客サイト](fleet.md)を管理します。
- [ヘッドレスクライアント](api.md)を接続し、[テーマ](themes.md)を作成して[プラグイン](plugins.md)を追加します。

## ビルドと検証

依存関係を導入したチェックアウト先で PATH に Python 3.12 を設定して使います。`pnpm docs:build` で `dist/docs/index.html` に検索可能なオフラインマニュアルを作成します。ソースアーカイブは `HEAD` にコミット済みのファイルから作ります。

```sh
pnpm lint
pnpm type-check
pnpm test
pnpm build
pnpm docs:build
pnpm credits:check
pnpm release:build
pnpm release:verify
```

## MDHAPS 1.9.1 への更新

`1.3.1` から `1.9.1` への更新にはマイグレーション `031` が必要です。API、管理画面、使用中のテーマを一緒に更新してください。PostgreSQL で翻訳を比較する方法が変わります。マイグレーションで既存のページが書き換わることはありません。[翻訳の確認手順](translations.md)を参照してください。

既存のサイトを更新する前に、[バックアップを作成し、復元を試してください](recovery.md)。[サーバーの更新](production.md)では、API、管理画面、使用中のテーマを同じリリースにそろえます。`1.0.1` から `1.2.0` に更新すると、データベースのリビジョンが `027` から `028` に変わります。新しいテーブルには、下書きとインポート元の対応関係が記録されます。以前のスキーマに戻すとこの対応関係は失われますが、下書きとアップロード済みのファイルは残ります。

`1.2.0` から `1.3.1` に更新しても、データベースのリビジョンは `028` のままです。`core/api/requirements.txt` に従って API の依存パッケージを更新し、`dnspython` をインストールしてください。独自のインポートクライアントを使用する場合は、プレビューとインポートの両方で `rights: true` を送信します。内容を確認して下書きを作成するときは、`confirm: true` も送信してください。

[ビジュアルエディター](visual-editor.md)でページセットを試してみてください。全体スタイルを保存すると、すぐにテーマ全体に反映されます。[インポートウィザード](transfer.md)では URL を確認して下書きを作成できます。公開は別の手順で行います。

## コミュニティとライセンス

MDHAPS は [MIT ライセンス](../../LICENSE)の下で商用も含め無償で利用できます。コピーや重要な部分の配布時には著作権表示と許諾文を残します。依存関係には各自の条件があります。[クレジット表記とソースリポジトリ](../../THIRD_PARTY_NOTICES.md)を参照します。

[貢献する](contributing.md) · [セキュリティ問題を非公開で報告する](security.md) · [マニュアルを翻訳する](localization.md)

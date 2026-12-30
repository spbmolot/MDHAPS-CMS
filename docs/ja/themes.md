# テーマの構築と切り替え

## フロントエンドを選ぶ

テーマは Next.js アプリと `theme.json` マニフェストから成ります。サイトプロセスがページを配信し、API が有効なマニフェストを読んで機能を確認します。管理画面で選択すると設定が変わります。対応するフロントエンドのデプロイと通信の切り替えは別途行います。

新規の Studio サイトには `MDHAPS_THEME=studio` を指定します。初期値は `default` です。サンプルには空のデータベースと設定ディレクトリが必要です。更新時は選択済みのテーマを維持します。インストーラーは API の有効なテーマを確認し、稼働中のビルドのバージョン、言語、ブロックをマニフェストと照合します。

| テーマ  | 場所             | ローカルポート | ページブロック                                                                                         |
| ------- | ---------------- | -------------- | ------------------------------------------------------------------------------------------------------ |
| Default | `themes/default` | `3010`         | `hero`, `features`, `text`, `gallery`, `stats`, `faq`, `quote`, `steps`, `pricing`, `container`, `cta` |
| Studio  | `themes/studio`  | `3012`         | `hero`, `service_grid`, `stats`, `faq`, `quote`, `steps`, `pricing`, `container`                       |

各 `container` の `blocks` リストには 1〜12 個のセクションを配置できます。コンテナはもう 1 段だけ入れ子にできます。`hero` と `service_grid` は最上位に置いてください。翻訳にも同じ規則が適用されます。

Default はブログ、コンテンツページ、検索を備え、Studio は専門家の紹介と相談機能を備えたサービスカタログです。どちらも画面は 10 言語対応です。辞書から UI ラベルを、CMS から翻訳済みのコンテンツを取得します。画面の言語を変えても記事が原文のままなら[翻訳フロー](translations.md)を確認します。

## Default をローカルで起動する

初期化済み API を `8020` で起動します。依存関係を導入後、ルートで次を実行します。Windows のドライブ文字は大文字にします。パッケージスクリプトは webpack を選びます。

```bash
pnpm --filter @mdhaps/sdk build
pnpm --filter @mdhaps/theme-default dev
```

標準ページを公開し、言語別 URL を開いてタイトル、リンク、メディアを確認します。テーマプロセスに `/api/theme-runtime` を要求します。`theme`、`version`、`locales`、`reservedSlugs`、`pageBlocks` が実際のビルドの内容を示します。

- ビルド前に `NEXT_PUBLIC_API_URL` にブラウザー向けオリジンを `/api` なしで指定します。コンパイル後のブラウザーコードに残るため、変更後はテーマを再ビルドします。
- 起動時に `MDHAPS_API_URL` に `/api` を含むサーバー側のアドレスを指定します。内部アドレスや認証情報をブラウザー設定に入れないでください。
- Default の即時更新には API の `THEME_REVALIDATE_URL` をテーマの `/api/revalidate` エンドポイントに向けます。両サービスで非公開の `REVALIDATE_SECRET` を共通にします。公開時に API が隣接するランタイムエンドポイントを確認します。[設定](configuration.md)を参照してください。

## Studio を隔離環境で試す

繰り返せるデモには使い捨ての API 環境が手早く使えます。Python 環境を有効にし、依存関係を導入してルートで次を実行します。テストはサンプルを取り込み、ビルド済みテーマを起動し、Chromium で実ページを確認します。プロフィールの応答は模擬します。

```bash
pnpm --filter @mdhaps/codegen build
node examples/studio/types.mjs --check
pnpm --filter @mdhaps/theme-studio build
pnpm exec playwright install chromium
python examples/studio/smoke.py
```

継続利用するデモでは `8021` に空の API を用意し、専用のデータベース、設定、アップロード先、シークレットを使います。API 設定でブラウザーのオリジンを許可し、別の端末でルートから Studio を起動します。

```powershell
$env:NEXT_PUBLIC_API_URL = 'http://127.0.0.1:8021'
pnpm --filter @mdhaps/theme-studio build
$env:MDHAPS_API_URL = 'http://127.0.0.1:8021/api'
pnpm --filter @mdhaps/theme-studio start
```

Studio はリクエストごとにコンテンツを取得します。API の `THEME_RUNTIME_URL` を `http://127.0.0.1:3012/api/theme-runtime` に向け、`THEME_REVALIDATE_URL` は未設定にします。ランタイム応答が Studio を示すことを確認します。対象の管理者アクセストークンを `MDHAPS_TOKEN` に入れます。`core/api` から各プレビューを実行し、計画を確認してから対応するコマンドに `--apply` を付けて実行します。空の環境にはサンプル 6 件と翻訳 54 件が公開されます。

```bash
python -m scripts.site_bundle import ../../examples/studio/site.json --url http://127.0.0.1:8021 --content ../../examples/studio/content.json
python -m scripts.site_bundle import ../../examples/studio/site.json --url http://127.0.0.1:8021 --content ../../examples/studio/content.json --apply
python ../../examples/studio/translations.py --url http://127.0.0.1:8021
python ../../examples/studio/translations.py --url http://127.0.0.1:8021 --apply --set-source-ru
```

`--set-source-ru` を指定するとサイト全体の既定言語が変わります。原文がロシア語のデモでのみ使ってください。全言語で共通の最短期間は `minimum_weeks`、担当者は `specialist` で指定します。週数を使わない場合は翻訳可能な `duration` に入力します。

`/services/house` と `/specialists/vera` を確認し、アラビア語に切り替え、隔離した配信環境で相談フォームを試します。以後のプロファイル取り込みでは既存アドレスとの競合を避けるため `--content` を省きます。

## 派生テーマの開発とデプロイ

1. `themes/` 配下の新しいディレクトリにビルド、依存関係、環境ファイルを除いて既存テーマをコピーします。固有のパッケージ名とディレクトリ識別子を使います。マニフェスト、ランタイムエンドポイント、スクリプト、ポートを更新し、`THEMES_DIR` から API がディレクトリを参照できることを確認します。
2. 宣言したブロックをすべてレンダラーに実装し、アプリの固定ルートを予約して辞書を更新します。[ビジュアルエディター](visual-editor.md)と結果を比べ、[API ガイド](api.md)で型を生成します。モバイルでの長い翻訳、未訳、リンク先が未公開のケースを試します。
3. 存在しない slug が HTTP 404 を返すことを確認します。`loading.tsx` は `notFound()` を呼ぶルートの上位に置かないでください。ストリーミングですでに HTTP 200 が送られることがあります。下書きプレビューの応答は公開キャッシュから除外します。
4. サイトをバックアップします。空きポートに新レンダラーをデプロイして機能を確認し、設定とプロキシ経路を同時に切り替えます。切り戻し用に旧ビルドと設定を残します。公開拒否の原因は、要求されたページブロックに稼働中のレンダラーが未対応である場合があります。

両テーマは組み込みの 10 言語のうち、サイトで有効な言語を使います。既定言語の接頭辞なしの URL を確認します。翻訳がない場合は原文と `canonical` を確認してください。`hreflang` には閲覧できる公開済みの版だけを含めます。`NEXT_PUBLIC_SITE_URL` に公開先の URL を設定し、翻訳の公開前と公開停止後のタイトルとリンクを比較します。

## ジェネレーターで最初のサイトを作る

リポジトリのルートでサービス会社 `agency`、雑誌 `journal`、問い合わせ付きカタログ `catalog` のいずれかを選びます。新しいディレクトリを指定します。JavaScript には `--javascript`、通常の CSS には `--no-tailwind` を追加します。

```bash
pnpm --filter create-cms-theme build
node packages/create-cms-theme/dist/index.js --defaults my-site --starter agency
cd my-site
pnpm install --ignore-workspace
pnpm dev
```

ポート 3000 の `/ru/services` を開きます。API 未設定時はローカルの見本を表示し、問い合わせは送信できません。サーバーを停止し、Redis を使い承認を必須としない空のテスト環境を用意します。端末で末尾が `/api` の `MDHAPS_API_URL` と一時的な管理者トークン `MDHAPS_TOKEN` を設定します。別のマシンへの接続には HTTPS を使います。

```bash
pnpm cms:check
pnpm cms:apply
```

最初のコマンドは書き込みを行わずに `theme.json` と権限、競合を確認します。次のコマンドはモデル、翻訳、フォームを作成して見本を公開します。再開と削除のため `.mdhaps-starter.json` を Git の外で保存します。トークンを解除し、API の設定を残して公開オリジンを `MDHAPS_SITE_URL` に指定します。

```bash
pnpm lint
pnpm build
pnpm start
```

ページはリクエストごとに生成されます。旧設定を保存し、`THEME_REVALIDATE_URL` を空にして、`THEME_RUNTIME_URL` を新しいビルドの `/api/theme-runtime` に設定します。有効化の前に API を再起動します。IP ごとの制限には信頼済みプロキシを介して `/api/public/forms/` を直接 API に転送します。

新しい URL でサービスを公開します。雑誌は `/ru/articles`、カタログは `/ru/products` を開きます。スマートフォンでの言語切替、タイトルと `canonical`、404 応答、問い合わせの受信を確認します。API サーバーの `themes/my-site/` にマニフェストを置き、テーマを有効にして検証済みのプロセスに転送します。更新時はマニフェストのバージョンを上げ、切替前に再確認します。

同じテストサイトで見本を削除する際は一時的にトークンを設定し、`pnpm cms:remove` を実行します。スキップした項目を確認します。編集済みまたは参照されている記事、モデル、言語、フォーム、問い合わせは残ります。先に独自のホームページを用意してください。

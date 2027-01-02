# ソースとマニュアルのリリース

**`2.0.0-rc.1` はリリース候補版です。隔離されたテスト用コピーだけで使用してください。更新前に以前のコードを保存し、データをバックアップして、元に戻せることを確認します。**

## リリース候補への移行

`maintenance/1.9` ブランチの移行用バージョン `1.9.1` はバックアップ内のファイルを検証し、データベースのリビジョン `031` を使います。コードをサイトのバックアップと一緒に保管します。`2.0.0-beta.3` からの更新ではリビジョン `032` を維持します。ロールバックでは対応するコードとデータを一緒に復元してください。

`2.0.0-beta.2` から `2.0.0-rc.1` への更新には `031` → `032` のマイグレーションが必要です。API、バックグラウンド処理、管理画面を同時に更新し、[バックアップ](recovery.md)、[編集キュー](content.md)、[翻訳](translations.md)、[公開準備](seo.md)を確認してください。

マイグレーション `032` では、既存のコンテンツと公開済みの翻訳のタグにインデックスを作成します。サイトはこのインデックスを使ってタグで絞り込み、関連記事を検索します。タグの変更とインデックスの更新は同じトランザクションで行われます。サイトのコピーでマイグレーション `032` の所要時間を測ってください。更新中は書き込みを停止し、バックアップとタグのインデックスに必要なディスク容量を確保してください。

## ダウンロードするファイル

[リリースページ](https://github.com/spbmolot/MDHAPS-CMS/releases/tag/v2.0.0-rc.1)から `2.0.0-rc.1` のファイルをダウンロードし、展開前にチェックサムを確認してください。

| ファイル                       | 用途                                                                        |
| ------------------------------ | --------------------------------------------------------------------------- |
| `mdhaps-2.0.0-rc.1.tar.gz`          | インストーラーと設定例を含む Linux 用ソース                                 |
| `mdhaps-2.0.0-rc.1.zip`             | 同じファイルの Windows 用 ZIP 版                                            |
| `manifest.json`                | Git リビジョン、ツールのバージョン、各ファイルのパス、サイズ、権限、SHA-256 |
| `SHA256SUMS`                   | 両ソースアーカイブとマニフェストのチェックサム                              |
| `mdhaps-2.0.0-rc.1-docs.zip`        | 10 言語のオフラインマニュアル                                               |
| `mdhaps-2.0.0-rc.1-docs.zip.sha256` | マニュアルのチェックサム                                                    |

プロジェクト名付きの添付ファイルを使います。GitHub が自動生成する Source code は内容やチェックサムが異なる場合があります。導入時はネットワークから依存関係を取得します。オフラインで読むにはマニュアルをすべて展開し、フォルダー内の `index.html` を開きます。

## ダウンロードの検証

対象環境用のアーカイブと `SHA256SUMS` を同じフォルダーに保存します。導入前にリポジトリ、タグ、チェックサムの入手元を確認します。チェックサムは破損を検出しますが、単独で発行者の身元は証明できません。不一致があれば中止し同じリリースから対応するファイルを再取得します。

Linux はダウンロード先で次を実行します。3 ファイルを一緒に確認するには両アーカイブとマニフェストを取得し、`sha256sum --check SHA256SUMS` を実行します。

```bash
grep -F '  mdhaps-2.0.0-rc.1.tar.gz' SHA256SUMS | sha256sum --check --strict &&
  tar -xzf mdhaps-2.0.0-rc.1.tar.gz
```

Windows は PowerShell を使います。未使用の展開先を選びます。

```powershell
$archive = "mdhaps-2.0.0-rc.1.zip"
$expected = (Get-Content SHA256SUMS | Where-Object { $_.EndsWith("  $archive") })
if (@($expected).Count -ne 1) { throw "Missing or duplicate checksum" }
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $archive).Hash -ne $expected.Split(" ")[0]) {
    throw "SHA-256 mismatch"
}
Expand-Archive -LiteralPath $archive -DestinationPath .\mdhaps-download
```

検証後に `mdhaps-2.0.0-rc.1` を開き、[インストールガイド](installation.md)に従います。切り戻し時に同じ版を復元できるようマニフェストとアーカイブを保管します。

## 保守担当者のローカルビルド

リリースブランチのクリーンなクローンを使います。`.node-version` と `package.json` のバージョンを確認し、Python 3.12 環境を有効にして依存関係を導入します。Linux に `python3` しかなければ `python` の代わりに使います。

```sh
git status --short
pnpm install --frozen-lockfile
python -m pip install -r core/api/requirements-dev.txt
python tools/reference.py --check
python tools/credits/generate.py --check
pnpm docs:check
pnpm test:release
pnpm lint
pnpm type-check
pnpm test
pnpm build
```

`package.json` のサイトバージョン、`core/api/pyproject.toml` のプロジェクトバージョン、`__version__`（`core/api/app/__init__.py` 内）を一致させます。パッケージ化前に変更をコミットします。再現性のためツールは Git の元の改行を含め `HEAD` を読みます。ローカル編集、ステージ済みの変更、未追跡ファイルはソースアーカイブに入りません。HTML 生成ツールは作業ツリーを読みます。

```sh
pnpm release:build
pnpm release:verify
pnpm docs:build
python tools/release/manual.py
```

ソースは `dist/release`、オフラインマニュアルは `dist/manual` に出力されます。新規ビルドには空の出力先を使います。ソースの出力先は変更できます。この例では指定タグとバージョン番号の一致も確認します。

```sh
python tools/release/source.py build --tag v2.0.0-rc.1 --output dist/candidate
python tools/release/source.py verify --tag v2.0.0-rc.1 --output dist/candidate
```

ビルドツールは両アーカイブのパス、種類、モード、内容を Git と照合します。リンク、大小文字の衝突、ローカルの環境ファイル、ソース内の一般的な実行時データを拒否します。パスのフィルターではソースに埋め込まれた秘密値を検出できないため、プッシュ前に手作業で確認します。[ライセンスとクレジット表記](licensing.md)も確認します。

## GitHub でのチェックと下書き

リリース候補は隔離したコピーで評価します。安定版 2.0 には各所有者の許可と 1 案件につき 30 日間の観測が必要です。サービスサイトでは問い合わせと CRM、メディアでは承認と公開、カタログではインポートと検索を確認します。重大な不具合、データ消失、原因不明の差異はリリース前に解消してください。1.x のサポート期間は未定です。

1. [CI](../../.github/workflows/ci.yml) では SQLite で更新を検証します。[切り戻しテスト](../../.github/workflows/profile.yml)では PostgreSQL を使い、nginx 経由でサイトにアクセスします。どちらも `v1.0.0` のコードから始め、スキーマを `026` から `032` に更新した後、以前のバージョンとデータを復元できることを確認します。SQLite のテストをローカルで再実行するには、リリースタグを含む Git クローンで `python deploy/installers/recovery_drill.py --require-node-build` を実行してください。
2. Actions の [Source distribution](../../.github/workflows/distribution.yml) を手動実行して候補版を試します。Linux と Windows の両方で両アーカイブを作成、検証します。各環境の形式を展開し、導入要件を確認し、ロックファイルから依存関係を導入します。
3. CI 結果で `mdhaps-source-Linux`、`mdhaps-source-Windows`、`mdhaps-offline-manual` を探します。成果物は 14 日間保持されます。手動実行ではリリースは作成されません。
4. リリースを決めた段階で検証済みコミットに `v2.0.0-rc.1` などの新しいタグを付けてプッシュします。`v*` タグはリポジトリ規則で保護します。タグ作成で CI と更新・切り戻し試験が再度実行されます。成功時は `contents: write` 権限を持つ別ジョブがマニフェスト、チェックサム、タグのコミットを確認し、1 回分のソースビルドと別のマニュアルビルドのファイルを[未公開の下書き](https://cli.github.com/manual/gh_release_create)に添付します。
5. 下書きを開き、添付を確認し、リリースノートに移行と切り戻しの手順を追加します。アップロードが中断した場合は途中の下書きを先に確認します。保守担当者が公開します。[npm へのパッケージ公開](../../.github/workflows/release.yml)と[サーバー更新](../../.github/workflows/deploy.yml)は別の作業です。

どちらの検証でも、スキーマを変更しない `1.2.0` から `1.3.0` への更新と、`1.3.0` および `1.3.1` から現行版への更新を確認します。次のコマンドで最後の更新とロールバックを試し、レコード、ファイル、インポート元との対応を照合してください。

```sh
python deploy/installers/recovery_drill.py --from-ref v1.3.1 --require-node-build
```

## 読み取り専用の互換性予測

候補版の `core/api` で、テスト用コピーを指す `DATABASE_URL` と、`CONFIG_DIR`、`THEMES_DIR` を設定します。有効なプラグインがある場合、`PLUGINS_DIR` にはそのファイルのコピーを指定します。SQLite はオフラインにし、ジャーナルと WAL が存在しないか空であることを確認します。PostgreSQL は単一の読み取り専用トランザクションを使います。どちらのコマンドも JSON を出力し、外部サービスを呼び出しません。

```sh
python -B -m scripts.upgrade_preflight --target 2.0.0-rc.1
python -B -m scripts.upgrade_preflight --target 2.0.0
```

最初のコマンドは 2.0.0-rc.1 の要件を確認します。次のコマンドは既知のスキーマ、ページブロック、テーマ、プラグイン、外部連携、キューから 2.0.0 との互換性を予測します。API バージョンの既定値は移行先のバージョンです。変更するには `--target-api`、`--target-sdk`、`--target-plugin-api` を指定します。1.9.0 のテスト環境で有効な Default テーマは 1.9 を許可しますが、`<2.0.0` の制限により 2.0 では `theme_incompatible` を返します。動作確認済みのテーマを使用してください。上限の書き換えだけでは互換性を証明できません。

終了コード 0 は既知の阻害要因なし、1 は検査エラー、2 は阻害要因あり、または情報不足です。`blockers` の問題を解消し、`unknowns` の根拠を集め、`warnings` と `not_checked` を確認します。承認済みの例外は理由、責任者、再評価日とともに別途記録します。例外を認めても検査の失敗は取り消されません。修正後に再検査します。

## アップグレードとロールバックのリハーサル

`v1.3.1` タグを含む信頼できるクローンのルートで、Python 3.12 と API の依存関係、Redis 用の Docker を用意し、PostgreSQL のツールを `PATH` (`initdb`, `pg_ctl`, `createdb`, `psql`, `pg_dump`, `pg_restore`) に追加します。Linux では一般ユーザーで実行します。例では `../mdhaps-1.9.1` に保存した 1.9.1 のソースを使用し、公開タグの存在を前提としません。レポートには未使用のファイル名を指定します。

```sh
python tests/compatibility/upgrade_path.py --latest-1x ../mdhaps-1.9.1 --candidate . --direct --require-2 --engine both --redis-docker --report upgrade-matrix.json
```

SQLite と PostgreSQL のそれぞれで、バックアップからの復元を含む 3 通りを検証します。1.3.1 から 2.0.0-rc.1 に直接更新する経路と、保存済みの 1.9.1 を経由する経路、1.9.1 から更新する経路です。最終 1.x より前に中間バージョンを追加するには、昇順で `--via` を繰り返します。

各段階でデータベースのリビジョン、記事、翻訳、ブロック、メディアファイル、フォーム、問い合わせを確認し、新規公開と新規問い合わせもテストします。[ロールバック](recovery.md)では旧版のコードを使い、元のバックアップを別の空のデータベースに復元します。保存時点のデータが残り、その後のテストデータが消えることを確認します。本番では事前に書き込みを止めるか、バックアップ後の変更を移す方法を決めてください。

`preflight_before` と `preflight_after` を比較します。障害や不明点が残ると検証は失敗します。`--require-2` 指定時の `two_ready` は 6 件すべての成功を示します。GitHub での公開には 1.9.1 以降の最終 1.x の公開タグが必要です。予行演習にはローカルコピーを使えます。このリリース候補版では、GitHub がタグ `v1.9.1` のソースコードを検証します。リリース候補版の下書きには `--draft --prerelease` を使います。

**バージョン 1.9.0 の検証結果。** Windows 上で SQLite 3.49.1 と PostgreSQL 17.6 を使った計 6 回の更新とロールバックの検証はすべて成功しました。1.3.1 では `schema_upgrade_required` がリビジョン 028 を示しました。031 への移行後、6 回とも `no_blockers_found` が返り、バックアップ内の検査対象の記事と問い合わせはすべて復元できました。

## 新規インストールと再起動

リリースの下書き作成前に[負荷とアップグレードの検査](../../.github/workflows/scale.yml)と[インストール検査](../../.github/workflows/installation-rehearsal.yml)を実行します。後者では Linux と Windows の空のディレクトリへのインストール、プロセス再起動、アップグレード、復元、Studio を確認します。ローカル実行には Chromium を含むワークフローの依存関係が必要です。ホスト型 Windows ランナーでは `--tcp-fixture` で Redis エミュレーターを有効にします。

`--clean` は 2 つのテーマを別々のディレクトリにインストールし、Studio を 10 言語で開いてアプリのプロセスを再起動します。Redis 導入済みの Linux では `--redis-server` を追加すると Docker は不要です。

```sh
python tests/compatibility/installation.py --clean --output clean-install.json
```

```sh
pnpm exec playwright install chromium
python tests/compatibility/installation.py --output installation-report.json
```

実機の再起動は新しい Windows と Linux のテストマシンで別途確認します。検査ツールは記事、フォーム、問い合わせを作成します。1.3.1 をインストールし、同じマシン上の別の候補版クローンからコマンドを実行します。`https://cms.test` は名前解決先がマシンのローカル IP となる HTTPS オリジンに置き換えます。テスト用認証局は `--ca` で指定します。インストール先の外に同じ検査記録ファイルを保持します。Studio では別サイトと別の記録ファイルを用意し、`examples/studio` をインポートして `--theme studio` を付け、全手順を繰り返します。

環境変数 `MDHAPS_ADMIN_EMAIL` と `MDHAPS_ADMIN_PASSWORD` を一時的に設定します。ログイン、公開、問い合わせの受信を確認します。

新規インストールした Windows と Linux の各テストサーバーで、バージョン `2.0.0-rc.1` を指定して `installed` と `rebooted` を順に実行します。Studio の場合は両方に `--theme studio` を追加します。途中でテストサーバーだけを再起動し、2 回目の確認まで手動でサービスを開始しないでください。マシン ID と起動 ID、API、管理画面、テーマ、プラグインサービスの自動起動、記事と問い合わせの保持を確認します。記録ファイルはサーバーごとに分けます。

以下は旧バージョンからの一連の手順です。候補版自体を確認する場合は、最初の 2 コマンドのバージョンを変更し、再起動の確認で終了します。

```sh
python tests/compatibility/installation_probe.py installed --origin https://cms.test --version 1.3.1 --receipt ../machine.json --disposable-site
```

OS を手動で再起動し、変数を再設定してサービスの起動を待ちます。ツールは同じマシンが再起動したことを確認します。

```sh
python tests/compatibility/installation_probe.py rebooted --origin https://cms.test --version 1.3.1 --receipt ../machine.json --disposable-site
```

バックアップを作成して検証し、サイトを 2.0.0-rc.1 に更新して新旧データを確認します。

```sh
python tests/compatibility/installation_probe.py upgraded --origin https://cms.test --version 2.0.0-rc.1 --receipt ../machine.json --disposable-site
```

検査記録を保持したまま 1.3.1 のコードとバックアップしたデータを復元します。

```sh
python tests/compatibility/installation_probe.py restored --origin https://cms.test --version 1.3.1 --receipt ../machine.json --disposable-site
```

元の記事と問い合わせを照合します。候補版でのみ作成したデータが消えていることを確認し、OS とテーマごとに結果を保存します。プロセスの自動再起動だけではマシンの再起動を確認できません。

同一バージョンの記録を集計すると、アドレス、マシン ID、レコード ID を除いた概要が得られます。OS ごとに候補版の別ファイルを指定します。終了コード 0 には両 OS と各マシンで異なる 2 回の起動が必要です。ファイルの真正性は別途確認してください。

```sh
python tests/compatibility/reboot_report.py --version 2.0.0-rc.1 ../windows-rc.json ../linux-rc.json
```

## 3 件の試験導入記録

ファイルはリポジトリの外に保管します。サービスサイト、メディア、カタログに別々の匿名コードを付け、許可書と確認結果の文書番号を記入します。合意済みの RTO と RPO を秒単位で、開始日を UTC で記入し、連続 30 日分の報告番号を記録します。未解決の重大な不具合、確定データの損失、説明できない欠落を毎日記入します。照合後にのみゼロを入力します。

古い記録を新しいテンプレートに移し、実測値を `actual_rto_seconds` と `actual_rpo_seconds` に記入します。いずれも合意した上限以内である必要があります。各案件のテンプレートにある 4 項目すべての根拠を記録してください。

```bash
python tests/compatibility/pilot_readiness.py --template ../pilots.json
python tests/compatibility/pilot_readiness.py --check ../pilots.json
```

送信または公開の実績が必要です。期間中の損失と欠落がゼロで、最終日に未解決の重大な不具合がないことを確認します。未記入の様式は不合格です。許可と証拠の確認およびリリース判断はチームが行います。

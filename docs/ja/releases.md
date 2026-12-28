# ソースとマニュアルのリリース

## ダウンロードするファイル

[MDHAPS のリリースページ](https://github.com/spbmolot/MDHAPS-CMS/releases)で同じバージョンのファイルをまとめてダウンロードしてください。以下はバージョン `1.3.1` のファイル名です。

| ファイル                       | 用途                                                                        |
| ------------------------------ | --------------------------------------------------------------------------- |
| `mdhaps-1.3.1.tar.gz`          | インストーラーと設定例を含む Linux 用ソース                                 |
| `mdhaps-1.3.1.zip`             | 同じファイルの Windows 用 ZIP 版                                            |
| `manifest.json`                | Git リビジョン、ツールのバージョン、各ファイルのパス、サイズ、権限、SHA-256 |
| `SHA256SUMS`                   | 両ソースアーカイブとマニフェストのチェックサム                              |
| `mdhaps-1.3.1-docs.zip`        | 10 言語のオフラインマニュアル                                               |
| `mdhaps-1.3.1-docs.zip.sha256` | マニュアルのチェックサム                                                    |

プロジェクト名付きの添付ファイルを使います。GitHub が自動生成する Source code は内容やチェックサムが異なる場合があります。導入時はネットワークから依存関係を取得します。オフラインで読むにはマニュアルをすべて展開し、フォルダー内の `index.html` を開きます。

## ダウンロードの検証

対象環境用のアーカイブと `SHA256SUMS` を同じフォルダーに保存します。導入前にリポジトリ、タグ、チェックサムの入手元を確認します。チェックサムは破損を検出しますが、単独で発行者の身元は証明できません。不一致があれば中止し同じリリースから対応するファイルを再取得します。

Linux はダウンロード先で次を実行します。3 ファイルを一緒に確認するには両アーカイブとマニフェストを取得し、`sha256sum --check SHA256SUMS` を実行します。

```bash
grep -F '  mdhaps-1.3.1.tar.gz' SHA256SUMS | sha256sum --check --strict &&
  tar -xzf mdhaps-1.3.1.tar.gz
```

Windows は PowerShell を使います。未使用の展開先を選びます。

```powershell
$archive = "mdhaps-1.3.1.zip"
$expected = (Get-Content SHA256SUMS | Where-Object { $_.EndsWith("  $archive") })
if (@($expected).Count -ne 1) { throw "Missing or duplicate checksum" }
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $archive).Hash -ne $expected.Split(" ")[0]) {
    throw "SHA-256 mismatch"
}
Expand-Archive -LiteralPath $archive -DestinationPath .\mdhaps-download
```

検証後に `mdhaps-1.3.1` を開き、[インストールガイド](installation.md)に従います。切り戻し時に同じ版を復元できるようマニフェストとアーカイブを保管します。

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
python tools/release/source.py build --tag v1.3.1 --output dist/candidate
python tools/release/source.py verify --tag v1.3.1 --output dist/candidate
```

ビルドツールは両アーカイブのパス、種類、モード、内容を Git と照合します。リンク、大小文字の衝突、ローカルの環境ファイル、ソース内の一般的な実行時データを拒否します。パスのフィルターではソースに埋め込まれた秘密値を検出できないため、プッシュ前に手作業で確認します。[ライセンスとクレジット表記](licensing.md)も確認します。

## GitHub でのチェックと下書き

1. [CI](../../.github/workflows/ci.yml) では SQLite で更新を検証します。[切り戻しテスト](../../.github/workflows/profile.yml)では PostgreSQL を使い、nginx 経由でサイトにアクセスします。どちらも `v1.0.0` のコードから始め、スキーマを `026` から `028` に更新した後、以前のバージョンとデータを復元できることを確認します。SQLite のテストをローカルで再実行するには、リリースタグを含む Git クローンで `python deploy/installers/recovery_drill.py --require-node-build` を実行してください。
2. Actions の [Source distribution](../../.github/workflows/distribution.yml) を手動実行して候補版を試します。Linux と Windows の両方で両アーカイブを作成、検証します。各環境の形式を展開し、導入要件を確認し、ロックファイルから依存関係を導入します。
3. CI 結果で `mdhaps-source-Linux`、`mdhaps-source-Windows`、`mdhaps-offline-manual` を探します。成果物は 14 日間保持されます。手動実行ではリリースは作成されません。
4. リリースを決めた段階で検証済みコミットに `v1.3.1` などの新しいタグを付けてプッシュします。`v*` タグはリポジトリ規則で保護します。タグ作成で CI と更新・切り戻し試験が再度実行されます。成功時は `contents: write` 権限を持つ別ジョブがマニフェスト、チェックサム、タグのコミットを確認し、1 回分のソースビルドと別のマニュアルビルドのファイルを[未公開の下書き](https://cli.github.com/manual/gh_release_create)に添付します。
5. 下書きを開き、添付を確認し、リリースノートに移行と切り戻しの手順を追加します。アップロードが中断した場合は途中の下書きを先に確認します。保守担当者が公開します。[npm へのパッケージ公開](../../.github/workflows/release.yml)と[サーバー更新](../../.github/workflows/deploy.yml)は別の作業です。

どちらのテストも、スキーマ変更を伴わない `1.2.0` → `1.3.0` と `1.3.0` から現行コードへの更新を追加で検証します。以下のコマンドで後者の更新とロールバックをローカルで試し、コンテンツ、ファイル、取り込み元との対応を照合してください。

```sh
python deploy/installers/recovery_drill.py --from-ref v1.3.0 --require-node-build
```

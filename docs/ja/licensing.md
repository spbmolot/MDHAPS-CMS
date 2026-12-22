# ライセンスとクレジット表記

## MDHAPS の利用

MDHAPS Team はソフトウェアと文書を [MIT ライセンス](../../LICENSE)で公開しています。無償で利用、変更、顧客向けのデプロイ、組み込んだ製品の販売ができます。すべてのコピーまたは重要な部分に著作権表示と許諾文を残します。`LICENSE` ファイル全体を同梱するのが簡単です。[OSI 公開の MIT 原文](https://opensource.org/license/mit)に許諾と無保証の規定があります。

MIT では公開フッターへのクレジット表記は任意です。紹介する場合は [GitHub 上の MDHAPS](https://github.com/spbmolot/MDHAPS-CMS) にリンクします。フッターを変更しても共有するコピーにライセンスを含める義務は残ります。独自コンテンツ、第三者のプラグイン、メディアは別途確認します。

## ソースへの同梱物

[第三者の権利に関する表示](../../THIRD_PARTY_NOTICES.md)には固定された npm パッケージ、Python の依存関係、Compose で宣言したサービスの上流プロジェクトへのリンクがあります。それぞれ個別のライセンスが適用されます。ソースアーカイブには画面に使う次の素材の表示が含まれます。

- [Inter](https://github.com/rsms/inter) は [Fontsource](https://github.com/fontsource/font-files) から取得しています。フォントファイルと一緒に作者の表示と [SIL Open Font License](../../licenses/inter-OFL.txt) を残します。
- [Lucide](https://github.com/lucide-icons/lucide) は [Feather](https://github.com/feathericons/feather) 由来のアイコンを含みます。配布するアイコンに[両方の表示](../../licenses/lucide-react.txt)を付けます。
- [Tiptap](https://github.com/ueberdosis/tiptap) はエディターを提供します。[MIT の表示](../../licenses/tiptap.txt)はパッケージが使う上流ソースのリビジョンから取得しています。

ソースアーカイブには導入済み依存関係、コンテナイメージ、外部モデル、サイトの内容は含まれません。一覧には任意のプラットフォームと開発ツールも含まれます。Python 要件は直接依存を示します。推移的依存の正確な構成はビルド環境で変わります。

Windows の [Memurai Developer](https://docs.memurai.com/en/config-license) は開発とテストに限り利用でき、連続使用 10 日で停止します。本番には別に用意した Redis サーバーか適切なライセンスのある互換サービスを選びます。実際のサーバー配布版の利用条件を確認します。

## 表示の確認と更新

ルートから Python 3.12 で次を実行します。クリーンなクローンでオフライン検証できます。

```bash
python tools/credits/generate.py --check
python -m unittest discover -s tools/credits
```

1. 依存関係変更後に追加と削除の報告を確認します。公開された成果物の正確なバージョン、リポジトリの所有者、ライセンスファイルを確認します。パッケージ情報、[npm レジストリ](https://www.npmjs.com/)、[PyPI](https://pypi.org/) を参照し、上流の構成部品の表示を残します。
2. `tools/credits/upstream.tsv` に確認済みのバージョンまたは要件、ライセンス、リポジトリの正規 URL を反映します。不明または曖昧な項目に MIT を割り当てないでください。画面素材が変わったら `licenses/` の新しい文面を上流リリースと照合し、`ASSETS`（`tools/credits/generate.py` 内）を更新します。SHA-256 は LF 改行の UTF-8 テキストが対象です。
3. 索引を再生成して差分を確認し、更新を同じ変更にまとめます。

```bash
python tools/credits/generate.py
python tools/credits/generate.py --check
git diff -- THIRD_PARTY_NOTICES.md tools/credits licenses
```

## ビルドの配布

クリーンなチェックアウトで pnpm の依存関係をロックファイルどおりに導入し、対象プラットフォームの依存関係を含む専用仮想環境を使います。新しい出力先を指定します。

```bash
python tools/credits/generate.py --bundle dist/credits
```

1. `inventory.json` を確認します。補助ツールは導入済みの推移的依存も含め、取得できる npm の最上位の表示と Python 配布物のライセンスファイルをコピーします。有効な環境の全配布物を含むため、実際に出荷するファイルと照合します。
2. `missing_texts` の各項目を対応する上流リリースと照合して解決します。コンパイル済みチャンク、入れ子や同梱のソース、ネイティブライブラリ、生成素材を個別に確認します。コマンドの成功は収集完了を示すだけで、法令遵守を証明するものではありません。
3. 該当するライセンス文、著作権とクレジット表記、必要なソースや変更情報を同梱します。[Apache 2.0 の再配布に関する第 4 条](https://www.apache.org/licenses/LICENSE-2.0)を参照します。実際のサービスの版、特に [Redis のバージョン表](https://redis.io/legal/licenses/)と [Grafana のライセンス](https://github.com/grafana/grafana/blob/v10.2.2/LICENSE)を別途確認します。再配布前にイメージのダイジェストを記録します。

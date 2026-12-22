# 顧客サイトの管理

## 顧客環境を分離する

`FLEET_DIR` は制作会社の API だけで設定します。ソースのチェックアウト先と公開アップロード先の外にアクセス制限付きのディレクトリを用意し、絶対パスを指定して API を再起動します。レジストリは制作会社の 1 つの環境が管理します。データベース、シークレット、アップロード先、ポート、Redis、検索インスタンスは顧客ごとに分けます。検索インデックス名はサイト間で重複する場合があります。

1. `/sites` を開きます。`admin` または `super_admin` のロールと `users:manage`、`settings:manage` の権限が必要です。ブランド設定で会社名、アクセントカラー、必要に応じてロゴを設定します。顧客サイトのデザインと個人設定は独立しています。
2. 雑誌または Studio の初期テンプレートを選び、`forma-studio` など一意のコードを付けます。`sites/forma-studio/instance.json` で生成されたポートを確認し、レジストリ内の `private/forma-studio.json` から初期認証情報を非公開で取得します。初回ログイン時にパスワードを変更します。
3. 専用の Redis を用意します。次の PowerShell 例ではローカルのポート 6388 に準備済みのインスタンスがあり、指定ディレクトリに新しいサイトがあると仮定します。準備完了の表示を待ち、管理画面でサイトを確認します。

```powershell
$env:FLEET_DIR = 'D:\MDHAPS-Agency'
$site = Join-Path $env:FLEET_DIR 'sites/forma-studio'
$env:SITE_REDIS_URL = 'redis://127.0.0.1:6388/0'
$py = '.\.venv\Scripts\python.exe'
& $py deploy/installers/fleet_site.py prepare --site $site
& $py deploy/installers/fleet_site.py run --site $site --redis-url $env:SITE_REDIS_URL
```

## 権限の委任と運用

アクセス管理でアカウントを作り、顧客を選んで割り当てを保存します。`fleet_client` ロールでは担当サイトの概要が表示されます。編集にはサイト内で別のロールが必要です。制限付きの顧客としてログインし、他サイト、バックアップ、運用担当者の操作にアクセスできないことを確認します。

一括チェックでサービス状態、バージョン、最新バックアップ、操作履歴を確認します。CMS、テーマ、プラグインの更新前にサイトをバックアップし、更新後に結果を確認します。ドメインを登録しても所有権の証明にはなりません。公開時は DNS、本番プロセス、TLS を設定し、ドメイン変更のたびにプロキシ設定の断片を確認して適用します。ローカル起動ツールは開発用です。[サーバーへのデプロイ](production.md)と[復元](recovery.md)を参照してください。

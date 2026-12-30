# バックアップ、復元、切り戻し

バックアップにはデータベース、WebP 版を含むアップロード、設定、`approved.json` を含むローカルプラグイン、存在する場合は `core/api/.env` を `api.env` として保存したコピーが含まれます。非公開で保管します。ソースのリリースか正確な Git コミット、サービス設定、証明書、ファイル以外で渡した秘密値は別に保存します。Redis、ClickHouse、外部ストレージの復元は別途計画します。検索インデックスはコンテンツから再構築します。

## アーカイブを作成して検証する

バックアップ担当者として実行します。例はサービス用インストーラーの既定パスを使います。開発用チェックアウトなら `core/api` でルートの `.venv` のインタープリターを使います。整合性のある移行用スナップショットには API、バックグラウンドジョブ、プラグインホストを含む書き込みを止めます。稼働中の定期バックアップではファイルとデータベース行の取得時刻が多少ずれる場合があります。

例のパスを作成ログの正確なアーカイブ名に置き換えます。`verify` はサイトのデータを置換せず読み取ります。`--match-release` には一致する API とマイグレーションファイルが必要です。必要なら `--expected-revision` で対象アーカイブに記録されたリビジョンを指定します。

```bash
cd /var/www/mdhaps/core/api
sudo venv/bin/python scripts/backup.py create --label manual --keep 14
sudo venv/bin/python scripts/backup.py list
ARCHIVE=/var/www/mdhaps/backups/mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz
sudo venv/bin/python scripts/backup.py verify "$ARCHIVE" --match-release
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
$py = '.\venv\Scripts\python.exe'
& $py scripts\backup.py create --label manual --keep 14
if ($LASTEXITCODE) { throw 'Backup failed' }
& $py scripts\backup.py list
$archive = 'C:\Sites\mdhaps\backups\mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz'
& $py scripts\backup.py verify $archive --match-release
if ($LASTEXITCODE) { throw 'Verification failed' }
```

- `--keep` はラベルごとに適用されます。夜間タスクはラベルなしを 14 件、更新では `before-update` を 10 件保持します。`--keep 0` はその実行での削除を無効にします。`pre-restore` のコピーとリリースのスナップショットの容量を監視します。
- Linux は `mdhaps-backup.timer`、Windows は `MDHAPS backup` のスケジュールタスクを確認します。直近の実行結果とディスクの空きを確認します。予定があるだけでは成功したとは限りません。
- プラグインの場所が独自ならサブコマンドの前に `--plugins-dir` を指定し、定期実行、作成、復元で統一します。旧形式 1 はローカルのプラグインファイルを変更しません。別途コピーを残します。

## 外部ストレージ

1. サイト専用の保存先をマウントします。バックアップサービスから意図したボリュームにアクセスできることを確認してから、マウント先に空の `.mdhaps-offsite` を作ります。このマーカーで未マウントを検出できます。
2. インストール先、データフォルダー、両バックアップ先の外に秘密鍵用ディレクトリを用意します。`keygen` を一度実行し、鍵のコピーを独立した安全な場所に保管します。対応するアーカイブが必要な間は古い鍵も残します。
3. 両方の絶対パスを `core/api/.env` に追加します。Windows は必要に応じて UNC パスなどスケジュールタスクが使える場所を指定します。両方空ならローカルだけに保存します。鍵やマーカーがない場合や設定が不完全な場合は失敗します。

```bash
cd /var/www/mdhaps/core/api
sudo touch /mnt/remote/mdhaps-site/.mdhaps-offsite
sudo venv/bin/python scripts/backup.py keygen /etc/mdhaps/keys/site.key
```

```dotenv
MDHAPS_OFFSITE_DIR=/mnt/remote/mdhaps-site
MDHAPS_BACKUP_KEY_FILE=/etc/mdhaps/keys/site.key
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
New-Item -ItemType File -Path 'X:\mdhaps-site\.mdhaps-offsite'
.\venv\Scripts\python.exe scripts\backup.py keygen C:\Ops\keys\site.key
```

```dotenv
MDHAPS_OFFSITE_DIR=X:/mdhaps-site
MDHAPS_BACKUP_KEY_FILE=C:/Ops/keys/site.key
```

再度作成し、外部の暗号化済み `.tar.gz.enc` ファイルと `config/.last-offsite-backup.json` を確認します。ローカルの `.tar.gz` も機密扱いにします。別に保管した鍵で外部コピーから復元できることを確認します。ローカルのマウントポイントだけでは別のマシンにコピーがあると確認できません。

## 別の環境に復元する

1. アーカイブに合う信頼できるソース、準備済み Python 環境、空のデータディレクトリ、同じデータベースエンジンを使います。元のサイトとデータベースは維持します。PostgreSQL では別の空データベースと `pg_dump`、`pg_restore`、`psql` を用意します。復元前に `init_db.py` を実行しないでください。展開とデータフォルダーの複製に必要な一時容量を確保します。
2. 復元先はオフラインに保ちます。API とプラグインホストを停止し、定期書き込み、外部通知、連携を無効にします。テスト用に Redis と検索の別インスタンスを使います。テスト環境を本番データベースに接続しないでください。
3. 復元先でアーカイブを検証します。暗号化済みなら `MDHAPS_BACKUP_KEY_FILE` で対応する鍵を渡します。保存された設定が必要なら `verify --extract-env` でサイト外の新規非公開ファイルを指定します。認証情報、パス、URL を確認、調整してから対象の `core/api/.env` を書きます。復元コマンドはこのファイルを保持します。
4. 次のコマンドは復元先のデータベースと管理対象データフォルダーを置き換えます。必ずパスとアーカイブを確認し、自動の安全用バックアップは有効のままにします。PostgreSQL スキーマが保存時のリビジョンと違う場合は空のデータベースに復元します。別リリースのアーカイブなら先に対応するソースを用意します。

```bash
cd /srv/recovered/core/api
ARCHIVE=/mnt/remote/mdhaps-site/mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz.enc
export MDHAPS_BACKUP_KEY_FILE=/etc/mdhaps/keys/site.key
venv/bin/python scripts/backup.py verify "$ARCHIVE" --match-release && \
  venv/bin/python scripts/backup.py restore "$ARCHIVE" --match-release --yes
```

```powershell
Set-Location C:\Recovered\core\api
$py = '.\venv\Scripts\python.exe'
$archive = 'X:\mdhaps-site\mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz.enc'
$env:MDHAPS_BACKUP_KEY_FILE = 'C:\Ops\keys\site.key'
& $py scripts\backup.py verify $archive --match-release
if ($LASTEXITCODE) { throw 'Verification failed' }
& $py scripts\backup.py restore $archive --match-release --yes
if ($LASTEXITCODE) { throw 'Restore failed' }
```

## 更新失敗時の切り戻し

通信を止めたまま全書き込みプロセスを停止し、バックアップタスクの終了を待ちます。対象サーバーで更新ログに記載の検証済み `before-update` アーカイブと以前のソーススナップショットを使います。以下はローカルソースからの導入で、確認済みアーカイブの明示指定、正しい配置先設定、検証済みの追加バックアップを前提にします。PostgreSQL でスキーマの版をまたぐ復元は別の空データベースを先に選びます。現行コードは旧版と異なる場合があるため、上書き操作の前に対応するコードで別途検証します。

```bash
set -e
cd /var/www/mdhaps/core/api
sudo systemctl stop mdhaps-admin mdhaps-theme mdhaps-api mdhaps-plugins
name=mdhaps-YYYYMMDD-HHMMSS-fff-before-update
archive="/var/www/mdhaps/backups/$name.tar.gz"
source_dir="/var/www/mdhaps/backups/source-$name"
sudo test -f "$source_dir/package.json"
sudo venv/bin/python scripts/backup.py verify "$archive"
sudo venv/bin/python scripts/backup.py restore "$archive" --yes
sudo MDHAPS_SOURCE_DIR="$source_dir" bash /var/www/mdhaps/deploy/installers/update.sh --no-backup
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
Stop-Service -Name mdhaps-admin,mdhaps-theme,mdhaps-api,mdhaps-plugins -ErrorAction Stop
$name = 'mdhaps-YYYYMMDD-HHMMSS-fff-before-update'
$archive = "C:\Sites\mdhaps\backups\$name.tar.gz"
$env:MDHAPS_SOURCE_DIR = "C:\Sites\mdhaps\backups\source-$name"
if (!(Test-Path "$env:MDHAPS_SOURCE_DIR\package.json")) { throw 'Release missing' }
$py = '.\venv\Scripts\python.exe'
& $py scripts\backup.py verify $archive
if ($LASTEXITCODE) { throw 'Verification failed' }
& $py scripts\backup.py restore $archive --yes
if ($LASTEXITCODE) { throw 'Restore failed' }
& 'C:\Sites\mdhaps\deploy\installers\update.ps1' -NoBackup
```

Git から導入した場合はリリースディレクトリの代わりに以前のコミットを使い、上記のソースディレクトリ用チェックは行いません。対応データを復元し、`MDHAPS_SOURCE_DIR` を解除して導入済み更新ツールに `--ref COMMIT --no-backup` または `-Ref COMMIT -NoBackup` を渡します。`COMMIT` を記録した識別子に替えます。これらのフラグは更新時のバックアップを省くため、検証済みの復元用コピーがある場合だけ使います。

## 復元を確認する

サービスからデータディレクトリへのアクセスを確認し、設定の秘密値を保護します。[サーバーの準備状態](production.md)、管理者ログイン、公開済み翻訳、メディア URL、プラグイン承認、検索、次回バックアップを確認します。検索が有効で更新時に再構築していなければ、対象環境で `python scripts/reindex_search.py` を `core/api` から実行します。最後に確認できた公開内容と比較し、通信再開前にスナップショット時刻と復元所要時間を記録します。

## 元ファイルの検証

バックアップの作成、検証、復元時に、元ファイルを SQLite または PostgreSQL のスナップショット内のメディア情報と照合します。ファイルの有無とサイズに加え、記録があれば `SHA-256` も確認します。不一致があれば古い世代を削除する前に新しいバックアップを拒否します。書き込みを止めて再作成し、別の環境で復元を試してください。

SQLite を初めて復元する際、既定のプラグインフォルダーには未変更の `plugins/README.md` と空の `.gitkeep` を残せます。ほかのデータがある場合は保管したまま、空の復元先を指定します。

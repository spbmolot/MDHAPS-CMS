# 备份、恢复与回滚

站点备份包含数据库、上传文件（含 WebP 衍生版本）、配置、带 `approved.json` 的本地插件，以及存在时将 `core/api/.env` 复制为 `api.env` 的副本。请妥善保密。单独保存源码发行版或确切的 Git 提交、服务设置、证书及通过文件之外的方式提供的密钥。分别规划 Redis、ClickHouse 和外部存储的恢复。搜索索引根据内容重建。

## 创建和验证归档

以备份操作员身份运行。命令使用服务安装程序的默认位置。开发副本从 `core/api` 使用根目录 `.venv` 下的解释器运行。要取得一致的迁移快照，请暂停 API、后台任务和插件宿主等所有写入。线上定时备份捕获文件和数据库行的时间可能略有不同。

将示例归档路径替换为创建日志中的确切名称。`verify` 读取归档而不替换站点数据。`--match-release` 要求 API 和迁移文件匹配。必要时用 `--expected-revision` 指定该归档记录的修订号。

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

- `--keep` 对每个标签分别生效。每夜任务保留 14 份无标签归档。更新保留 10 份 `before-update` 副本。`--keep 0` 禁用本次命令的自动清理。注意 `pre-restore` 副本和发行快照的空间占用。
- Linux 检查 `mdhaps-backup.timer`，Windows 检查 `MDHAPS backup` 计划任务。查看上次执行结果和可用磁盘空间。设定了计划并不能确认备份成功。
- 如使用自定义插件位置，在子命令前指定 `--plugins-dir`。定时、创建和恢复命令都需保持一致。旧版格式 1 会保留本地插件文件不变，请另存副本。

## 外部存储

1. 为此站点挂载独立目标。确认备份服务可访问指定卷后，才在挂载目录创建空标记文件 `.mdhaps-offsite`。标记有助于发现挂载缺失。
2. 在安装目录、数据目录和两处备份位置之外准备私钥目录。执行一次 `keygen`。单独保留一份受保护的密钥副本。只要仍需相应归档，就应保留旧密钥。
3. 将两个绝对路径加入 `core/api/.env`。Windows 上选择计划任务可访问的路径，必要时使用 UNC 路径。两项均为空时只在本地备份。密钥缺失、配置不完整或无标记都会导致备份失败。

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

再次创建备份。确认外部存储上有加密的 `.tar.gz.enc` 文件并检查 `config/.last-offsite-backup.json`。本地 `.tar.gz` 仍含敏感信息。用另存的密钥验证能否从外部副本恢复。仅凭本地挂载点无法确认另一台机器上存有副本。

## 恢复至独立目标

1. 使用与归档匹配的可信源码、准备好的 Python 环境、空数据目录及相同的数据库引擎。保持原站点和数据库完整。使用 PostgreSQL 时另备一个空数据库，确保可用 `pg_dump`、`pg_restore` 和 `psql`。恢复前不要运行 `init_db.py`。为解压归档和复制数据目录留出临时空间。
2. 恢复目标保持离线。停止 API 和插件宿主，禁用定时写入、对外通知和集成。测试使用其他 Redis 和搜索实例。切勿将测试安装连接到线上数据库。
3. 在目标上验证归档。加密归档请通过 `MDHAPS_BACKUP_KEY_FILE` 提供匹配密钥。如需归档中的设置，使用 `verify --extract-env` 指向站点外新建的私密文件。检查并调整凭据、路径和网址后再写入目标 `core/api/.env`。恢复命令会保留此文件。
4. 以下命令会替换目标数据库和受管理的数据目录。先核对路径和归档。保持自动安全备份开启。若 PostgreSQL 结构与归档的修订版不同，请恢复到空数据库。归档来自其他版本时先准备匹配的源码。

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

## 回滚失败的更新

保持流量暂停。停止所有写入进程，等待备份任务结束。在受影响的服务器上使用更新日志指明的、已验证的 `before-update` 归档和上一版源码快照。以下示例假定使用本地源码安装、明确指定已审核的归档、目标设置正确并另有经过验证的备份。若 PostgreSQL 跨结构版本恢复，请先选择独立的空数据库。当前代码可能与上一版不同，请在原地操作前使用匹配的代码另行验证。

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

Git 安装使用先前的提交替代发行目录，此时不要执行上面的源码目录检查。恢复匹配的数据后取消设置 `MDHAPS_SOURCE_DIR`，用 `--ref COMMIT --no-backup` 或 `-Ref COMMIT -NoBackup` 运行已安装的更新程序。将 `COMMIT` 替换为记录的标识。这些选项会跳过更新程序的备份，仅可在已验证恢复副本后使用。

## 确认恢复

检查服务能否访问数据目录，保护配置中的密钥。检查[服务器就绪状态](production.md)、管理员登录、已发布译本、媒体网址、插件批准列表、搜索及下一次备份。若搜索已启用且更新程序没有重建索引，在目标环境中执行 `python scripts/reindex_search.py`，工作目录为 `core/api`。将数据与上次已知发布的内容比较。恢复流量前记录快照时间和恢复耗时。

## 检查原始文件

创建、验证和恢复备份时，系统会将原始文件与 SQLite 或 PostgreSQL 快照中的媒体记录进行比对，检查文件是否存在、大小是否一致，并核对已记录的 `SHA-256`。如有不符，系统会在轮换前拒绝新备份。请暂停写入，重新备份，再在独立环境中测试恢复。

首次恢复 SQLite 时，默认插件目录可以保留未修改的 `plugins/README.md` 和空的 `.gitkeep` 文件。如果存在其他数据，请保留原文件并选择空的目标目录。

# 服务器安装、更新与监控

**`2.0.0-rc.1` 是候选版本。只在隔离的测试副本上使用。升级前请保留旧版代码，备份数据并验证回退流程。**

在隔离的服务器上运行服务安装程序，让 MDHAPS 独立管理站点、服务名称、所选端口和代理配置。工作站请用[本地安装程序](installation.md)。更改已有安装前安排维护窗口，准备[验证过的备份](recovery.md)。

## 开始前

1. 准备带 `apt-get` 和 `systemd` 的 Ubuntu 或 Debian，或具有管理员访问权的 Windows Server。系统应能使用 Python `3.12`。构建需要 Node.js `>=24.24.0 <25` 和 pnpm `8.15.0`。安装脚本可安装系统软件包，以管理员权限运行前请检查脚本。
2. 将域名指向此主机。允许端口 `80` 和 `443` 的流量，检查 IPv4 和 IPv6 记录。内部端口留给本地进程。若已有代理或负载均衡器终止 TLS，开放流量前请调整其源站和转发配置。
3. 为浏览器会话准备专用 Redis。Linux 会在本地安装 Redis。Windows 默认使用位于 `127.0.0.1:6379` 或 `MDHAPS_REDIS_URL` 指定地址的现有服务器。可选的 `MDHAPS_REDIS=1` 选择 Memurai Developer，仅供开发或测试，详见[厂商常见问题](https://www.memurai.com/faq)。
4. 小型站点可选 SQLite，或准备空的 PostgreSQL 数据库、其所有者和兼容的客户端工具。服务器安装程序均不会代建 PostgreSQL 数据库。请为依赖、构建、上传文件、临时恢复和备份预留空间。
5. 核验发行包校验和，将代码解压到目标之外的独立目录。保留此版本以备使用。私有仓库请使用可信的检出副本，通过 `MDHAPS_SOURCE_DIR` 传入路径。切勿将访问令牌放进仓库网址。

## Linux 配合 nginx 和 systemd

在源码目录执行。交互式安装程序会询问目标路径、域名、端口、服务、数据库和管理员凭据。目标默认为 `/var/www/mdhaps`。

```bash
sudo MDHAPS_SOURCE_DIR="$PWD" bash deploy/installers/install.sh
```

无人值守安装时，通过受保护的作业变量注入 `MDHAPS_ADMIN_PASSWORD`。替换示例中的域名和地址。下方命令通过 Certbot 申请 Let's Encrypt 证书，启用搜索并保持 ClickHouse 关闭。每个站点只用一种安装方式。

```bash
sudo --preserve-env=MDHAPS_ADMIN_PASSWORD \
  MDHAPS_NONINTERACTIVE=1 MDHAPS_SOURCE_DIR="$PWD" \
  MDHAPS_INSTALL_DIR=/var/www/mdhaps MDHAPS_DOMAIN=cms.example.org \
  MDHAPS_ADMIN_EMAIL=admin@example.org MDHAPS_DB=sqlite \
  MDHAPS_HTTPS=1 MDHAPS_LE_EMAIL=admin@example.org \
  MDHAPS_SEARCH=1 MDHAPS_ANALYTICS=0 bash deploy/installers/install.sh
```

在宿主机执行以下检查。若 `systemd` 不可用，脚本可能仅写入文件而未启动服务，此时应视为安装尚未完成。

```bash
sudo nginx -t
sudo systemctl status mdhaps-api mdhaps-admin mdhaps-theme mdhaps-plugins --no-pager
sudo systemctl list-timers mdhaps-backup.timer
sudo journalctl -u mdhaps-api -u mdhaps-admin -u mdhaps-theme -n 60 --no-pager
```

## Windows Server 配合 IIS 和 NSSM

在源码目录以管理员身份打开 Windows PowerShell。安装程序使用 Chocolatey、IIS URL Rewrite 和 ARR、NSSM 以及可选的 win-acme。先准备好 Redis 连接。默认目标为 `C:\Sites\mdhaps`。

```powershell
$env:MDHAPS_SOURCE_DIR = (Get-Location).Path
.\deploy\installers\install.ps1
```

无人值守安装时，将 `MDHAPS_ADMIN_PASSWORD` 和 `MDHAPS_REDIS_URL` 注入隔离的配置进程。开始前替换示例值。该方案使用已有 Redis。Windows 安装程序不会安装 ClickHouse。

```powershell
$env:MDHAPS_NONINTERACTIVE = '1'
$env:MDHAPS_SOURCE_DIR = (Get-Location).Path
$env:MDHAPS_INSTALL_DIR = 'C:\Sites\mdhaps'
$env:MDHAPS_DOMAIN = 'cms.example.org'
$env:MDHAPS_ADMIN_EMAIL = 'admin@example.org'
$env:MDHAPS_DB = 'sqlite'
$env:MDHAPS_HTTPS = '1'
$env:MDHAPS_LE_EMAIL = 'admin@example.org'
$env:MDHAPS_REDIS = '0'
$env:MDHAPS_SEARCH = '1'
.\deploy\installers\install.ps1
```

检查服务状态、备份任务和安装日志。

```powershell
Get-Service -Name mdhaps-api,mdhaps-admin,mdhaps-theme,mdhaps-plugins
Get-ScheduledTaskInfo -TaskName 'MDHAPS backup'
Get-Content -LiteralPath 'C:\Sites\mdhaps\logs\install.log' -Tail 60
```

## 安装程序参数

| 变量                                                                               | 含义                                                                                                                                                |
| ---------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| `MDHAPS_SITE_NAME`、`MDHAPS_DOMAIN`                                                | 站点名和主机名，不含协议和路径。                                                                                                                    |
| `MDHAPS_THEME` | 新建 Studio 站点时设置 `MDHAPS_THEME=studio`。默认值为 `default`。导入示例需要空数据库和空配置目录。升级会保留所选主题。安装程序检查 API 启用的主题，并将运行中的版本、语言和区块与清单进行核对。 |
| `MDHAPS_PORT_API`、`MDHAPS_PORT_ADMIN`、`MDHAPS_PORT_THEME`、`MDHAPS_PORT_PLUGINS` | 内部端口。默认起始值为 `8020`、`3011`、`3010`、`8030`。请选择互不相同的可用端口。                                                                   |
| `MDHAPS_DB`                                                                        | `sqlite` 或 `postgresql`。使用 PostgreSQL 时还要设置 `MDHAPS_DB_HOST`、`MDHAPS_DB_PORT`、`MDHAPS_DB_NAME`、`MDHAPS_DB_USER`、`MDHAPS_DB_PASSWORD`。 |
| `MDHAPS_SEARCH`、`MDHAPS_PORT_SEARCH`                                              | `1` 安装本地 Meilisearch，`0` 跳过。                                                                                                                |
| `MDHAPS_ANALYTICS`、`MDHAPS_PORT_ANALYTICS`                                        | 仅限 Linux。`1` 安装 ClickHouse，`0` 跳过。                                                                                                         |
| `MDHAPS_HTTPS`、`MDHAPS_LE_EMAIL`                                                  | 设置 `1` 并提供联系地址以自动签发证书。                                                                                                             |
| `MDHAPS_OFFSITE_DIR`、`MDHAPS_BACKUP_KEY_FILE`                                     | 外部归档目录和独立私钥文件。参见[恢复](recovery.md)。                                                                                               |

Linux 上可通过配置进程环境传入其他变量，或把变量名加入 `sudo --preserve-env`。仅通过受保护的作业步骤传入密钥。检查生成的 `core/api/.env` 和文件权限，避免在 CI 中打印密钥。仅通过服务环境传入的设置请另存一份。

在新服务器上，`MDHAPS_SEARCH=0` 会跳过本地安装 Meilisearch，并在 `core/api/.env` 中写入 `SEARCH_ENABLED=false`。新安装的本地环境也会关闭搜索。已有站点未设置此项时，搜索保持启用。要使用外部服务，请设置 `SEARCH_ENABLED=true` 并配置[搜索](search.md)。重启 API 后，在 `core/api` 中运行 `python scripts/reindex_search.py`。

在本地启动时，`node start.js` 会读取当前主题。对于 Studio，启动脚本会设置 `THEME_RUNTIME_URL=http://127.0.0.1:3012/api/theme-runtime` 并清空 `THEME_REVALIDATE_URL`。Default 使用端口 `3010` 上的 `/api/revalidate`。要更改端口，请设置 `THEME_PORT`。切换主题后请重启应用。

## 就绪与监控

替换命令中的示例源地址。还需从站点网络外探测公开服务。登录前验证 TLS 证书和 HTTP 跳转。生产站点的管理登录需要 HTTPS 且来源须精确列入 `ADMIN_ORIGINS`。

```bash
cd /var/www/mdhaps
curl -fsS https://cms.example.org/api/health/ready
curl -fsS https://cms.example.org/api/health/editorial
core/api/venv/bin/python deploy/operations/monitor.py public --url https://cms.example.org
```

```powershell
Set-Location C:\Sites\mdhaps
Invoke-RestMethod https://cms.example.org/api/health/ready
Invoke-RestMethod https://cms.example.org/api/health/editorial
.\core\api\venv\Scripts\python.exe deploy\operations\monitor.py public --url https://cms.example.org
```

- 检查 `/api/health/live` 确认 API 进程，`/api/health/ready` 确认公开服务就绪，`/api/health/editorial` 确认数据库和会话存储。Redis 中断可能阻止编辑工作，此时读者仍可看到页面。
- 在 `/admin/login` 登录，验证上传和译文页面。若已启用搜索，请检查索引。确认缺失页面返回 HTTP 404。只批准并同步经审核的[插件](plugins.md)。
- 用 `/api/health/operations` 检查队列和数据库健康状况。监控密钥只授予 `operations:read`。监控配置保存在站点外，仅监控账号可访问。运行 `test-alert` 验证投递，定期执行 `check`。`accept` 模式会创建和删除公开测试内容，请在隔离的预发布站点使用。仅在启用搜索时检查搜索功能。

以下是 Linux 监控配置文件示例。Windows 请将绝对路径换为本地路径，如 `C:/Sites/mdhaps`。先设置外部备份标记。替换所有占位符并使用真实告警接收端。

```json
{
  "MDHAPS_MONITOR_URL": "https://cms.example.org",
  "MDHAPS_MONITOR_OWNER": "ops-on-call",
  "MDHAPS_MONITOR_ALERT_URL": "https://alerts.example.org/replace-me",
  "MDHAPS_MONITOR_API_KEY": "replace-me",
  "MDHAPS_MONITOR_DISK": "/var/www/mdhaps",
  "MDHAPS_MONITOR_BACKUP_MARKER": "/var/www/mdhaps/config/.last-offsite-backup.json",
  "MDHAPS_MONITOR_STATE": "/var/lib/mdhaps-monitor/incidents.json"
}
```

```bash
core/api/venv/bin/python deploy/operations/monitor.py test-alert --config /etc/mdhaps/monitor.json --config-only
core/api/venv/bin/python deploy/operations/monitor.py check --config /etc/mdhaps/monitor.json --config-only
```

```powershell
.\core\api\venv\Scripts\python.exe deploy\operations\monitor.py test-alert --config C:\Ops\monitor.json --config-only
.\core\api\venv\Scripts\python.exe deploy\operations\monitor.py check --config C:\Ops\monitor.json --config-only
```

## 更新运行中的服务器

1. 检查剩余磁盘空间、工具版本及最近可恢复的归档。记录当前提交或发行目录。暂停写入并等待所有备份任务结束。先在预发布副本上测试。请先在网站副本上测量迁移 `032` 所需的时间。升级期间暂停写入，并为备份和标签索引预留足够的磁盘空间。
2. 将新版解压至独立目录，在已安装的站点中运行更新程序。将 `MDHAPS_SOURCE_DIR` 设为包含新源码树的目录。默认更新会创建 `before-update` 归档。脚本可能停止服务、迁移数据库、重新构建应用并刷新搜索索引。
3. 重复就绪检查并实际登录。确认定时备份与监控已恢复。若更新失败，保持流量暂停并按[恢复指南](recovery.md)操作。

```bash
sudo MDHAPS_SOURCE_DIR=/srv/releases/mdhaps-2.0.0-rc.1 bash /var/www/mdhaps/deploy/installers/update.sh
```

```powershell
$env:MDHAPS_SOURCE_DIR = 'C:\Releases\mdhaps-2.0.0-rc.1'
& 'C:\Sites\mdhaps\deploy\installers\update.ps1'
```

直接跟踪 Git 的安装请取消设置 `MDHAPS_SOURCE_DIR`，使用同一更新程序，Linux 加 `--ref`，Windows 加 `-Ref`，后接已审核标签或提交。若未提供新路径，本地副本会使用已保存的源码路径。要更改更新检查所用的公开网址，请设置 `MDHAPS_SITE_URL`。

单独部署 API 时，请在项目根目录构建镜像。下例使用 Python 3.12。为数据、配置、上传文件和备份挂载持久卷。通过环境变量传入连接参数和两个密钥。Linux 服务示例用 `ENVIRONMENT=production` 运行 `core/api/start.sh`。重启后检查 `GET /api/health/ready`。数据库不可用时应返回 HTTP 503。

```sh
docker build -t mdhaps-api:2.0.0-rc.1 -f core/api/Dockerfile .
```

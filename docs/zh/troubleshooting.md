# 故障排查

记录已安装的版本或提交、时间和时区、受影响的网址和语言、HTTP 状态、请求 ID 及上次成功的操作。共享日志前移除 Cookie、令牌、数据库网址、个人数据和密钥值。更改前保留原始配置及经过验证的归档。

## 定位故障层

在开发副本中执行以下命令。已部署的站点请将本地源地址替换为公开 HTTPS 源地址，对比公开响应与服务器内部 API 请求的结果。若使用其他端口，请相应替换。

```bash
node --version
pnpm --version
python3 --version
curl -i http://127.0.0.1:8020/api/health/live
curl -i http://127.0.0.1:8020/api/health/ready
curl -i http://127.0.0.1:8020/api/health/editorial
```

```powershell
node --version
pnpm --version
py -3.12 --version
curl.exe -i http://127.0.0.1:8020/api/health/live
curl.exe -i http://127.0.0.1:8020/api/health/ready
curl.exe -i http://127.0.0.1:8020/api/health/editorial
```

| 现象 | 优先检查 |
| --------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| `/api/health/live` 无响应 | 检查端口、API 进程、解释器、已安装依赖和启动日志。 |
| `/api/health/ready` 返回 `503` | 核实数据库和凭据、SQLite 数据目录写权限或 PostgreSQL 可用连接。 |
| `/api/health/editorial` 返回 `503` | 若数据库已就绪，检查 Redis 地址、凭据及可用性。 |
| 本地探测成功但公开网址失败 | 检查 DNS、证书、代理路由及服务绑定。查阅 nginx 或 IIS 日志。 |
| 仅管理后台失败 | 检查生产环境的 `/admin/login`、配置的基础路径、可信 HTTPS 来源、Redis 和 Cookie 处理。 |
| 仅搜索失败 | 检查 Meilisearch 和索引。其可用性独立于公开服务数据库的就绪状态。 |

## 安装和构建失败

- 在干净的源码目录运行 `node install.js --check`。若提示存在不受管理的 `core/api/.env`，请保留该文件。已有的本地安装使用 `node start.js --check`。全新安装需要独立目录。
- 使用 Node.js `>=24.24.0 <25`、pnpm `8.15.0` 和 Python `3.12`。若 Python 启动器选中其他版本，请将 `MDHAPS_PYTHON` 设为正确的可执行文件。现有 `.venv` 可能仍引用旧安装。修复依赖前检查其解释器。
- 若锁文件检查失败，确保所有 `package.json` 和 `pnpm-lock.yaml` 均来自同一发行版。保持 `--frozen-lockfile` 启用。检查系统临时目录、项目所在卷和依赖缓存所在卷的可用空间。
- 若缺失 `@mdhaps/sdk`，请在根目录安装工作区并构建 SDK，再启动任一前端。Windows 报 `Missing ActionQueueContext` 时，停止受影响的开发进程，用大写盘符重新打开仓库并通过 webpack 重启。若打包分块已过期，重建前仅移开已停止应用的 `.next` 目录。

```sh
pnpm install --frozen-lockfile
pnpm --filter @mdhaps/sdk build
node start.js --check
```

## 端口冲突与 Redis

只停止自己管理的进程，或在专用终端选择三个不同的端口。检查和启动使用同一组变量。示例仅更改本地启动器，Redis 端口保持不变。

```bash
export API_PORT=8040 ADMIN_PORT=3021 THEME_PORT=3020
node start.js --check && node start.js
```

```powershell
$env:API_PORT = '8040'
$env:ADMIN_PORT = '3021'
$env:THEME_PORT = '3020'
node start.js --check
if ($LASTEXITCODE -eq 0) { node start.js }
```

使用随附 Redis 时，核实容器及 `PONG` 响应。若使用外部实例，请与其运维人员核对配置的 `REDIS_URL`。保留其他会话和队列数据。清空整个 Redis 数据库可能影响无关站点。

```sh
docker compose ps redis
docker compose up -d --wait redis
docker compose exec -T redis redis-cli ping
```

## 登录、发布与媒体

- 连续登录失败后停止重试，等待配置的锁定期结束。默认每个 IP 和邮箱组合 15 分钟内最多失败五次。检查最初的管理员邮箱。重复安装不会重置已有密码。
- 若会话变化后收到 `401`，请重新登录。遇到 `403` 时检查账号[权限](roles.md)、确切的浏览器来源和生产 HTTPS 配置。若仅生产界面失败，检查构建和运行时的 `ADMIN_BASE_PATH=/admin`。更改 `NEXT_PUBLIC_API_URL` 后重新构建。
- 只有在发送用户选择的设置时网络中断，网站、Studio 和管理后台才会重新读取个人设置。如果选择已保存或账号已切换，就不会重新发送。仅当原值未变时，客户端才可在原超时时限内进行一次条件重试。
- 如果主题或语言保存失败，请核对账号和当前设置，再手动重试。管理后台的顶部栏也提供重试操作。此机制不会重试表单提交、分析数据上报或发布操作的 `POST` 请求。
- 页面未更新时先确认发布和语言状态。核对 `THEME_REVALIDATE_URL`、共享的 `REVALIDATE_SECRET` 及当前主题。Studio 若未配置缓存重新验证，请检查 `THEME_RUNTIME_URL`。重试失败操作前在管理后台查看待处理任务。
- 若上传文件返回 `404`，将 `UPLOADS_DIR` 与 `/uploads/` 的代理映射比较。若沿用旧目录结构，请在 API 环境中运行 `python scripts/migrate_uploads.py --dry-run` 查看结果。移动文件前检查计划并备份。
- 若插件钩子阻止保存，请检查 plugin-host 日志、`PLUGIN_HOST_SECRET` 是否一致以及 `plugins/approved.json` 中批准的版本。修改插件代码后重启服务并在管理后台同步注册表。
- 在 Windows 上检查 `SameSite=Strict` 时，请先用 `pnpm exec playwright install webkit` 安装与项目锁定的 Playwright 版本匹配的浏览器，然后在项目根目录运行 `node tests/compatibility/browser_cookie_check.mjs webkit`。本地服务器会检查从其他网站跳转时实际收到的 Cookie。
- 如果浏览器无法读取导出文件，请检查文件访问权限并重新选择文件。遇到 `NotFoundError` 时，管理后台会在 80 毫秒后重试一次本地读取。读取成功并通过 UTF-8 编码检查之前，文件会保留在本机。读取期间离开页面会取消预览。
- 如果通过代理预览 Default 主题时返回 `HTTP 500`，请确认 HTTPS 连接在代理处终止，并且下一段连接使用主题服务器支持的协议。重新构建并重启主题服务。请在日志中隐藏 `preview_token`。
- 草稿公开网址的 `404` 响应不应被缓存。取消发布后，原来公开的内容可能会一直显示到缓存失效为止。请在 `/api/health/operations` 中检查主题队列，然后退出登录并访问该网址。

## 检查服务与数据库结构

以下示例使用默认服务目录。检查当前修订号并与发行版的最新迁移修订号比较。命令仅读取当前修订号。应用迁移前安排[标准更新](production.md)并准备[恢复](recovery.md)。避免手动将数据库标记为已升级。

```bash
cd /var/www/mdhaps/core/api
sudo venv/bin/python -m alembic current
sudo venv/bin/python -m alembic heads
sudo journalctl -u mdhaps-api -u mdhaps-plugins -n 80 --no-pager
sudo systemctl status mdhaps-backup.timer --no-pager
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
.\venv\Scripts\python.exe -m alembic current
.\venv\Scripts\python.exe -m alembic heads
Get-Content -LiteralPath 'C:\Sites\mdhaps\logs\mdhaps-api.log' -Tail 80
Get-ScheduledTaskInfo -TaskName 'MDHAPS backup'
```

若负载较高时反复出现 `503`，检查 `/api/health/operations/pool`，需要 `operations:read` 权限。检查等待连接数、超时及所有进程的数据库连接总预算。大型目录首次 [SEO 审核](seo.md)可能耗时数分钟。强制刷新前查看进度。搜索出错时先检查[搜索设置](search.md)再重建索引。

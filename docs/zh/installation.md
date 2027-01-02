# 安装与更新 MDHAPS

**`2.0.0-rc.1` 是候选版本。只在隔离的测试副本上使用。升级前请保留旧版代码，备份数据并验证回退流程。**

在开发工作站使用本地启动器。它绑定回环接口，以开发模式运行 Next.js。公开站点请在专用服务器上使用 Linux 或 Windows Server 安装程序。脚本会安装软件包、更改服务和代理设置，还可能申请证书。

## 选择源码

核对本地压缩包的校验和，解压到新目录。从它的上级目录开始，确认 `package.json` 中的版本为 `2.0.0-rc.1`。

从 1.9.1 或 `2.0.0-beta.2` 升级时，请将数据库从 `031` 迁移到 `032`。请先在网站副本上测量迁移 `032` 所需的时间。升级期间暂停写入，并为备份和标签索引预留足够的磁盘空间。

```sh
cd mdhaps-2.0.0-rc.1
node -p "require('./package.json').version"
```

## 本地环境要求

- Node.js `>=24.24.0 <25`、pnpm `8.15.0`、Python `3.12`（含 `venv` 和 `pip`）。
- Docker 和支持 `up --wait` 的 Compose v2，或已有的 Redis 实例。若使用独立实例，检查前设置 `MDHAPS_REDIS_URL`。管理会话需要 Redis。
- 可访问依赖软件源的网络和可写工作目录。Windows 路径须以大写盘符开头，如 `D:\Projects\MDHAPS-CMS`。
- 已包含 SQLite。连接 PostgreSQL 需已有数据库，且用户有权创建及迁移其结构。

必要时安装指定版本的 pnpm。此全局 npm 命令会更改本机包管理器。自动检测选错解释器时，可用 `MDHAPS_PYTHON` 指向 Python 可执行文件。

```sh
npm install -g pnpm@8.15.0
node install.js --check
```

预检读取源码目录并检查工具版本。不会安装软件包、创建数据库、启动容器或连接外部数据库。实际安装前确认 Docker 守护进程已运行。

## 首次本地运行

```sh
node install.js
node start.js --check
node start.js
```

按提示输入管理员邮箱和独立密码。密码至少 8 个字符，UTF-8 编码最多 72 字节。安装程序会要求确认，并隐藏交互输入的密码。

1. 安装时创建 `.venv`，根据 `core/api/requirements.txt` 和 `pnpm-lock.yaml` 安装依赖，并构建 SDK。
2. 未设置外部 Redis 地址时，Compose 只会在 `127.0.0.1:6381` 启动 Redis。安装程序创建 `core/api/.env`，其中包含随机生成的应用、会话和缓存重新验证密钥。请妥善保密。
3. 安装程序检查 Redis，执行与 `core/api/app/db/init_db.py` 相同的迁移、角色和管理员创建流程。默认本地数据库为 `data/mdhaps.db`。
4. `node start.js --check` 检查已安装文件、可用端口、API 设置与 Redis。启动器等待 `/api/health/editorial` 就绪后才启动两个前端。Next.js 首次编译页面时，请求可能耗时较长。

| 组件 | 默认网址 | 端口覆盖变量 |
| --------- | -------------------------------------------------------- | ------------- |
| 站点 | [http://127.0.0.1:3010](http://127.0.0.1:3010) | `THEME_PORT` |
| 管理后台 | [http://127.0.0.1:3011](http://127.0.0.1:3011) | `ADMIN_PORT` |
| API       | [http://127.0.0.1:8020/docs](http://127.0.0.1:8020/docs) | `API_PORT`    |

管理后台与 API 必须使用相同主机名。启动器启动时从 `config/theme-settings.json` 读取当前主题。默认主题使用端口 `3010`，Studio 使用 `3012`。按 `Ctrl+C` 停止启动器，Compose 服务会继续运行。API 退出后，如只需停止随附的 Redis，执行 `docker compose stop redis`。重新启动请运行 `docker compose up -d --wait redis`。

## 安装带示例内容的 Studio

在新站点首次安装时选择 Studio。请使用空数据库和空配置目录。安装程序会创建 6 条内容和 54 条译文。打开 [Studio](http://127.0.0.1:3012/services/house?lang=ar) 检查从右向左的排版。重新安装会保留修改。使用标准站点时可跳过此步骤。

```sh
node install.js --check --theme studio
node install.js --theme studio
node start.js --check
node start.js
```

## 本地自动化

从安装步骤的环境中提供 `MDHAPS_ADMIN_EMAIL` 和 `MDHAPS_ADMIN_PASSWORD`。不要在命令历史、日志或仓库文件中留下密码。交互终端可用隐藏输入提示仅为本步骤提供密码。在 CI 中从密钥库注入两项值并直接运行 `node install.js --yes`。缺少凭据时会在安装依赖前报错。

```bash
(
  export MDHAPS_ADMIN_EMAIL=admin@example.com
  read -rsp 'Administrator password: ' MDHAPS_ADMIN_PASSWORD
  export MDHAPS_ADMIN_PASSWORD
  node install.js --yes
)
```

```powershell
$env:MDHAPS_ADMIN_EMAIL = 'admin@example.com'
$secret = Read-Host 'Administrator password' -AsSecureString
try {
    $env:MDHAPS_ADMIN_PASSWORD = [Net.NetworkCredential]::new('', $secret).Password
    node install.js --yes
    if ($LASTEXITCODE) { throw 'Installation failed' }
} finally {
    Remove-Item Env:\MDHAPS_ADMIN_PASSWORD -ErrorAction SilentlyContinue
    $secret.Dispose()
}
```

| 可选设置 | 示例 | 作用 |
| --------------------- | ---------------------------------------------------------- | ------------------------------------------------------------------------------ |
| `MDHAPS_DATABASE_URL` | `postgresql+asyncpg://user:password@127.0.0.1:5432/mdhaps` | 本地安装使用 PostgreSQL。网址中的凭据须按百分号编码。 |
| `MDHAPS_REDIS_URL` | `redis://127.0.0.1:6379/2` | 使用指定 Redis 并跳过 Docker。已有实例也可使用 `rediss://`。 |
| `MDHAPS_PYTHON` | `C:\Python312\python.exe` | 用于创建虚拟环境的解释器。 |

更新源码后，用同一管理员邮箱再次安装可修复依赖或迁移本地开发副本。已有密码和生成的密钥会保留。安装程序会拒绝手工创建的 `core/api/.env`、归属不明的 SQLite 数据库，或受管理安装中与原来不同的连接网址。新站点请使用空目录。更换版本前另行保存数据和凭据。

## 后续步骤

登录管理后台并按[创建第一个站点](first-site.md)操作。添加可选服务请参阅[搜索](search.md)、[数据分析](analytics.md)和[插件](plugins.md)。自动安装及更新服务器参阅[服务器部署](production.md)，保护数据参阅[备份与恢复](recovery.md)，检查失败时参阅[故障排查](troubleshooting.md)。

# 开发与测试

## 项目目录

| 路径 | 修改位置 |
| -------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| `core/api/app` | FastAPI。路由注册在 `api/routes.py`，业务逻辑在 `services`，模型和查询在 `db` |
| `core/api/alembic/versions` | 按序执行的 SQLite 和 PostgreSQL 迁移 |
| `core/admin` | 编辑界面、Next.js 页面、翻译和会话客户端 |
| `themes/default`、`themes/studio` | 共用内容模型的两个公开站点主题 |
| `core/plugin-host`、`examples/plugins` | 扩展服务及 JavaScript 和 Python 示例插件 |
| `packages` | SDK、区块、表单、视觉设置、主题工具、插件和项目生成器 |
| `tests`、`core/api/tests` | 端到端场景、安全、负载、兼容性及 API 测试 |
| `deploy`、`infra` | 安装、更新、恢复、监控及代理配置 |
| `tools`、`docs` | 自动生成的参考资料、手册译文、署名和发行 |

## 工作站配置

贡献代码请使用 Git 克隆的仓库。安装 Node.js 24（从 24.24.0 起）、pnpm 8.15.0 和 Python 3.12。本地登录需要 Redis。按[安装指南](installation.md)准备 Docker Compose 或配置独立 Redis 实例。Windows 请用大写盘符打开项目，如 `D:\Projects\MDHAPS-CMS`。混用大小写可能导致 Next.js 模块重复加载。

```sh
git clone https://github.com/spbmolot/MDHAPS-CMS.git
cd MDHAPS-CMS
git switch -c feature/editor-preview
node install.js --check
node install.js
pnpm exec husky
```

安装程序会构建 SDK、创建 `.venv` 并配置 API。在每个运行 Python 的终端激活该环境。Linux 请执行下列命令。

```bash
source .venv/bin/activate
```

PowerShell 使用 Windows 激活命令。

```powershell
.\.venv\Scripts\Activate.ps1
```

在根目录安装测试依赖、检查端口可用性并启动应用。

```sh
python -m pip install -r core/api/requirements-dev.txt
node start.js --check
node start.js
```

检查[管理后台](http://127.0.0.1:3011)、[默认主题](http://127.0.0.1:3010)或 [Studio](http://127.0.0.1:3012) 以及[编辑服务就绪状态](http://127.0.0.1:8020/api/health/editorial)。启动器启动 API 和两个使用 webpack 的 Next.js 应用。主题根据 `config/theme-settings.json` 选择。修改 Python 代码后重启进程。用 `Ctrl+C` 停止应用。Redis 独立运行。可选服务见[搜索](search.md)和[插件](plugins.md)。

## 修改功能

1. 先编写可复现问题的测试。API 变更需覆盖授权与未授权访问、无效输入和重试。编辑器要考虑两个标签页同时保存及语言切换。
2. 注册带权限检查的 FastAPI 路由。在管理后台使用 `apiFetch`（位于 `core/admin/lib/api.ts`）。此客户端发送 Cookie 并刷新会话。将同步任务入队与内容更改放在同一事务中。
3. 若涉及共用模型，请更新 SDK、两个主题及示例。直接访问不存在的页面，确认实际返回 HTTP 404。新增界面控件请检查长标签、移动布局、键盘导航及阿拉伯语文字方向。
4. 同步更新手册所有已发布语言。修改 API 路由或设置后运行 `pnpm docs:reference`。新增依赖时按[许可指南](licensing.md)检查授权和署名。添加语言见[本地化](localization.md)。

## 迁移

使用独立的开发数据库。修改模型前按当前修订版准备空数据库。修改后从 `core/api` 执行下列命令，替换示例迁移标题。应用前检查生成的文件、数据转换及降级步骤。

```sh
alembic revision --autogenerate -m "add editorial preview"
```

更改列时使用 `op.batch_alter_table`。仅适用 PostgreSQL 的索引须判断数据库方言。保持升级和降级均可用，并为每种数据库引擎配置独立的 `DATABASE_URL` 重复验证。只生成一次修订版。

```sh
alembic upgrade head
alembic check
python -m pytest tests/test_migrations.py -q
```

## 提交拉取请求前的检查

构建前停止本地启动器。开发和构建进程同时写入 `.next` 可能损坏输出。在仓库根目录执行以下检查。

```sh
pnpm lint
pnpm type-check
pnpm test
pnpm build
pnpm test:installer
pnpm test:docs
pnpm test:release
pnpm docs:check
pnpm docs:build
python tools/reference.py --check
python tools/credits/generate.py --check
python -m unittest discover -s tools/credits
python -m pytest tests/security -q
```

从 `core/api` 运行 API 测试套件。诊断单项更改时可以指定测试文件路径。

```sh
python -m ruff check app scripts tests --select E9,F63,F7,F82
python -m pytest -q -rs
```

**警告。** 测试默认使用临时 SQLite 数据库。设置 `MDHAPS_TEST_DATABASE_URL` 会允许测试夹具删除并重建所选数据库的表。设置 `MEILISEARCH_TEST_URL` 的测试会清空测试索引。为 `CLICKHOUSE_TEST_HOST` 配置独立实例并授予创建和删除测试数据库的权限。检查测试摘要中跳过的集成测试。

浏览器测试会创建内容并更改设置。按照[持续集成](../../.github/workflows/ci.yml)中的 `e2e` 作业准备专用的数据库、上传目录、配置、Redis、Meilisearch 和 ClickHouse。创建测试管理员并设置 `E2E_ADMIN_EMAIL` 和 `E2E_ADMIN_PASSWORD`。释放应用端口。本地 Playwright 可能复用运行中的进程。在根目录执行以下命令。

```sh
pnpm exec playwright install chromium
pnpm test:e2e
```

## 诊断 CI 与提交变更

- 若安装依赖时中止，请检查 pnpm 版本，以及 `pnpm-lock.yaml` 是否与清单匹配。主动修改依赖后，请用该版本的 pnpm 更新锁文件并检查 Git 差异。
- 若本地构建成功但 CI 失败，检查导入路径大小写，在新克隆的仓库中安装。旧包的构建产物可能掩盖缺失的依赖。
- 若浏览器测试失败，查看 CI 摘要中的文件和行号。在本地复现并检查首个失败的请求。请妥善保密 Playwright 跟踪文件、截图与会话数据。登录失败时检查 Redis 和 API 设置中确切的管理后台来源。
- 提交前检查 `git diff --cached` 和 `git diff --cached --check`。排除密钥、备份、真实日志、数据库和客户上传文件。采用 Conventional Commits，如 `fix(admin): keep the preview language`。范围规则在 `.commitlintrc.json` 中。
- 向 `master` 发起拉取请求。说明问题、结果、检查与回滚步骤。界面变更附上不含个人数据的截图。若涉及已发布的包，用 `pnpm changeset` 附加变更说明。参见[贡献指南](contributing.md)和[发行](releases.md)。

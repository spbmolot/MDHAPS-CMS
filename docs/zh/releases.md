# 源码与手册发行

**`2.0.0-rc.1` 是候选版本。只在隔离的测试副本上使用。升级前请保留旧版代码，备份数据并验证回退流程。**

## 迁移到候选版本

`maintenance/1.9` 分支提供过渡版本 `1.9.1`，可验证备份文件，数据库版本为 `031`。请将代码与站点备份一同保存。从 `2.0.0-beta.3` 升级后，数据库仍为 `032`。回滚时一起恢复相互匹配的代码和数据。

从 `2.0.0-beta.2` 升级到 `2.0.0-rc.1` 需要执行 `031` → `032` 迁移。请同时更新 API、后台进程和管理界面。继续前先检查[备份](recovery.md)、[编辑队列](content.md)、[翻译](translations.md)和[上线准备](seo.md)。

迁移 `032` 会为现有内容和已发布译文中的标签建立索引。网站使用该索引按标签筛选内容并查找相关文章。标签变更和索引更新在同一事务中完成。请先在网站副本上测量迁移 `032` 所需的时间。升级期间暂停写入，并为备份和标签索引预留足够的磁盘空间。

## 下载内容

从[发布页面](https://github.com/spbmolot/MDHAPS-CMS/releases/tag/v2.0.0-rc.1)下载 `2.0.0-rc.1` 的文件，解压前请核对校验和。

| 文件                           | 用途                                                       |
| ------------------------------ | ---------------------------------------------------------- |
| `mdhaps-2.0.0-rc.1.tar.gz`          | Linux 源码，含安装程序和配置示例                           |
| `mdhaps-2.0.0-rc.1.zip`             | 相同内容的 Windows ZIP 包                                  |
| `manifest.json`                | Git 修订号、工具版本及每个文件的路径、大小、权限和 SHA-256 |
| `SHA256SUMS`                   | 两个源码包及清单的校验和                                   |
| `mdhaps-2.0.0-rc.1-docs.zip`        | 十种语言的离线手册                                         |
| `mdhaps-2.0.0-rc.1-docs.zip.sha256` | 手册校验和                                                 |

请使用带项目名称的附件。GitHub 自动生成的 Source code 包可能在内容及校验和上有所不同。安装时需联网下载依赖。离线阅读时请完整解压手册包，打开其中的 `index.html`。

## 验证下载

将对应平台的归档和 `SHA256SUMS` 下载到同一文件夹。运行安装程序前确认仓库、标签和校验和来源。校验和能发现文件损坏，但单凭校验和无法确认发布者身份。发现不匹配请停止，从同一发行版重新下载配套文件。

Linux 在下载目录执行以下命令。要一并检查三个文件，请下载两个归档和清单并运行 `sha256sum --check SHA256SUMS`。

```bash
grep -F '  mdhaps-2.0.0-rc.1.tar.gz' SHA256SUMS | sha256sum --check --strict &&
  tar -xzf mdhaps-2.0.0-rc.1.tar.gz
```

Windows 请使用 PowerShell。选择未使用的解压路径。

```powershell
$archive = "mdhaps-2.0.0-rc.1.zip"
$expected = (Get-Content SHA256SUMS | Where-Object { $_.EndsWith("  $archive") })
if (@($expected).Count -ne 1) { throw "Missing or duplicate checksum" }
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $archive).Hash -ne $expected.Split(" ")[0]) {
    throw "SHA-256 mismatch"
}
Expand-Archive -LiteralPath $archive -DestinationPath .\mdhaps-download
```

验证后打开 `mdhaps-2.0.0-rc.1` 并按[安装指南](installation.md)操作。保留清单和归档，以便回滚时恢复到程序的确切版本。

## 维护人员本地构建

使用发行分支的干净克隆。核对 `.node-version` 和 `package.json` 中的版本，激活 Python 3.12 环境并安装依赖。若 Linux 仅提供 `python3`，用它代替 `python`。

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

`package.json` 中的站点版本、`core/api/pyproject.toml` 中的项目版本和 `__version__`（位于 `core/api/app/__init__.py`）必须一致。打包前提交修改。构建工具读取 `HEAD`，包括 Git 中的原始换行符，以确保源码包可复现。本地修改、暂存更改和未跟踪文件不进入源码包。HTML 生成器则读取工作树。

```sh
pnpm release:build
pnpm release:verify
pnpm docs:build
python tools/release/manual.py
```

在 `dist/release` 查找源码包，在 `dist/manual` 查找离线手册。新构建使用空输出目录。可以选择其他源码输出目录。此例还检查所请求的标签与版本号是否一致。

```sh
python tools/release/source.py build --tag v2.0.0-rc.1 --output dist/candidate
python tools/release/source.py verify --tag v2.0.0-rc.1 --output dist/candidate
```

构建工具对照 Git 检查两个归档的路径、文件类型、权限模式和内容。遇到链接、大小写冲突、本地环境文件和源码目录中的常见运行数据时会拒绝打包。推送前请人工审核更改。路径筛选无法发现嵌入源码的密钥。另请检查[许可与署名](licensing.md)。

## GitHub 上的检查与草稿

请在隔离的副本上测试候选版本。发布稳定版 2.0 前，需要取得各所有者的许可，并对每个项目观察 30 天。服务网站检查咨询和 CRM，媒体网站检查审核与发布，目录网站检查导入和搜索。发布前解决严重故障、数据丢失和无法解释的差异。1.x 的支持期限尚未确定。

1. [持续集成](../../.github/workflows/ci.yml)使用 SQLite 测试升级，[回滚检查](../../.github/workflows/profile.yml)使用 PostgreSQL 并通过 nginx 访问站点。两项测试都从 `v1.0.0` 的代码开始，将数据库结构从 `026` 升级到 `032`，然后验证能否恢复到上一版本并还原其数据。如需在本地重复 SQLite 测试，请在包含发行标签的 Git 克隆仓库中运行 `python deploy/installers/recovery_drill.py --require-node-build`。
2. 在 Actions 中手动运行 [Source distribution](../../.github/workflows/distribution.yml) 测试候选版本。Linux 和 Windows 均构建并验证两种归档，解压各自平台的格式，检查安装前提并依据锁文件安装依赖。
3. 在 CI 结果中找到 `mdhaps-source-Linux`、`mdhaps-source-Windows` 和 `mdhaps-offline-manual`。构建产物保留 14 天。手动运行结束时不会创建发行版。
4. 决定发行后，才为验证过的提交推送新标签，如 `v2.0.0-rc.1`。通过仓库规则保护 `v*` 标签。创建标签会再次执行 CI 及升级回滚测试。成功后另一个具备 `contents: write` 权限的作业检查清单、校验和及标签指向的提交。它将一次源码构建和单独手册构建的文件附到[未发布的草稿](https://cli.github.com/manual/gh_release_create)中。
5. 打开草稿，检查附件，在发行说明中添加迁移和回滚步骤。若上传中断，请先检查未完成的草稿。发行由维护人员发布。[向 npm 发布包](../../.github/workflows/release.yml)和[更新服务器](../../.github/workflows/deploy.yml)需分别操作。

两项检查均涵盖不改变数据库结构的 `1.2.0` 到 `1.3.0` 升级，以及从 `1.3.0` 和 `1.3.1` 升级到当前版本。以下命令会验证最后一条升级路径及回滚。请核对记录、文件和导入来源的对应关系。

```sh
python deploy/installers/recovery_drill.py --from-ref v1.3.1 --require-node-build
```

## 以只读方式预估兼容性

在候选版本的 `core/api` 目录下，将 `DATABASE_URL` 指向测试副本，并设置 `CONFIG_DIR` 和 `THEMES_DIR`。如已启用插件，请将 `PLUGINS_DIR` 指向插件文件的副本。SQLite 数据库必须离线，且日志和 WAL 文件必须为空或不存在。PostgreSQL 使用一个只读事务。两条命令均输出 JSON，不调用外部服务。

```sh
python -B -m scripts.upgrade_preflight --target 2.0.0-rc.1
python -B -m scripts.upgrade_preflight --target 2.0.0
```

第一条命令检查 2.0.0-rc.1 的要求。第二条根据已知的架构、页面区块、主题、插件、集成和队列预估 2.0.0 的兼容性。API 版本默认为目标版本。可用 `--target-api`、`--target-sdk` 和 `--target-plugin-api` 指定其他版本。在 1.9.0 测试环境中，当前启用的 Default 主题支持 1.9，但受 `<2.0.0` 限制，对 2.0 返回 `theme_incompatible`。请使用已通过测试的主题版本。仅修改版本上限无法证明兼容性。

退出码 0 表示没有已知阻碍，1 表示检查出错，2 表示存在阻碍或缺少证据。请解决 `blockers` 中的问题，为 `unknowns` 补充证据，并审查 `warnings` 和 `not_checked`。单独记录已批准的例外事项、原因、负责人和复查日期。例外事项不会改变检查失败的结果。修正后再次运行检查。

## 升级和回滚演练

在带有 `v1.3.1` 标签的可信克隆仓库根目录下，准备 Python 3.12 和 API 依赖、用于运行 Redis 的 Docker，并将 PostgreSQL 工具加入 `PATH` (`initdb`, `pg_ctl`, `createdb`, `psql`, `pg_dump`, `pg_restore`)。在 Linux 上使用非特权账户。示例使用保存在 `../mdhaps-1.9.1` 的 1.9.1 源码快照，无需假定已发布该版本的标签。请给报告指定新文件名。

```sh
python tests/compatibility/upgrade_path.py --latest-1x ../mdhaps-1.9.1 --candidate . --direct --require-2 --engine both --redis-docker --report upgrade-matrix.json
```

在 SQLite 和 PostgreSQL 上各验证三条路径，包括从备份恢复。可从 1.3.1 直接升级至 2.0.0-rc.1，也可经保存的 1.9.1 副本升级。第三条路径从 1.9.1 开始。如需在最后一个 1.x 版本之前加入其他中间版本，请按升序重复指定 `--via`。

每一步都核对数据库修订号、内容记录、译文、区块、媒体文件、表单和客户咨询，并测试新发布的内容和新咨询。[回滚](recovery.md)时将原始备份恢复到另一个空数据库，并使用旧版代码。快照中的数据必须保留，此后创建的测试记录必须消失。生产网站应提前暂停写入，或约定如何迁移备份后的更改。

比较 `preflight_before` 和 `preflight_after`。如仍有阻塞项或未知项，检查将失败。指定 `--require-2` 时，`two_ready` 表示六个场景全部通过。通过 GitHub 发布需要最后一个 1.x 版本的公开标签，版本至少为 1.9.1。本地副本可用于演练。对于此候选版本，GitHub 会验证标签 `v1.9.1` 对应的源代码。候选版草稿使用 `--draft --prerelease` 创建。

**1.9.0 版本的验证结果。** Windows 上使用 SQLite 3.49.1 和 PostgreSQL 17.6 的六次升级及回滚测试全部通过。1.3.1 的 `schema_upgrade_required` 提示数据库修订号为 028。迁移到 031 后，六次检查均返回 `no_blockers_found`。恢复后备份中所有受检记录和咨询均完整保留。

## 全新安装和重启

创建发布草稿前运行[负载和升级检查](../../.github/workflows/scale.yml)以及[安装检查](../../.github/workflows/installation-rehearsal.yml)。后者覆盖 Linux 和 Windows 上的空目录安装、进程重启、升级、恢复及 Studio。本地运行需要工作流中的依赖项，包括 Chromium。在托管的 Windows 运行器上，`--tcp-fixture` 启用 Redis 模拟器。

使用 `--clean` 可将两个主题安装到不同目录，以十种语言打开 Studio 并重启应用进程。若 Linux 已安装 Redis，可添加 `--redis-server` 代替 Docker。

```sh
python tests/compatibility/installation.py --clean --output clean-install.json
```

```sh
pnpm exec playwright install chromium
python tests/compatibility/installation.py --output installation-report.json
```

请另行在全新的 Windows 和 Linux 测试机上验证实际重启。探测程序会创建发布内容、表单和咨询。先在测试机上安装 1.3.1，再从同一台机器上的独立候选版源码目录执行命令。将 `https://cms.test` 替换为域名解析到本机 IP 的 HTTPS 源地址。测试证书颁发机构可用 `--ca` 指定。请在安装目录外保留同一个检查记录文件。测试 Studio 时，在单独的网站上使用另一个记录文件，导入 `examples/studio`，添加 `--theme studio` 并重复所有步骤。

临时设置环境变量 `MDHAPS_ADMIN_EMAIL` 和 `MDHAPS_ADMIN_PASSWORD`。检查登录、发布和接收咨询。

在全新安装的 Windows 和 Linux 测试服务器上，分别使用版本 `2.0.0-rc.1` 依次执行 `installed` 和 `rebooted`。使用 Studio 时，两条命令都要添加 `--theme studio`。两次执行之间仅重启测试服务器。第二次检查前不要手动启动服务。探针会核对机器和启动标识，检查 API、管理后台、主题和插件服务是否自动启动，并确认发布内容及咨询记录仍在。每台服务器使用单独的记录文件。

下例给出从旧版开始的完整流程。若只检查候选版本，请修改前两条命令中的版本号，并在重启检查后结束。

```sh
python tests/compatibility/installation_probe.py installed --origin https://cms.test --version 1.3.1 --receipt ../machine.json --disposable-site
```

手动重启操作系统，重新设置变量并等待服务启动。探测程序会验证重启的是同一台机器。

```sh
python tests/compatibility/installation_probe.py rebooted --origin https://cms.test --version 1.3.1 --receipt ../machine.json --disposable-site
```

创建并验证备份，将网站升级至 2.0.0-rc.1，再检查新旧数据。

```sh
python tests/compatibility/installation_probe.py upgraded --origin https://cms.test --version 2.0.0-rc.1 --receipt ../machine.json --disposable-site
```

恢复 1.3.1 代码和备份数据，保留检查记录文件。

```sh
python tests/compatibility/installation_probe.py restored --origin https://cms.test --version 1.3.1 --receipt ../machine.json --disposable-site
```

核对原有的发布内容和咨询。仅在候选版中创建的数据必须消失。请按操作系统和主题保留测试结果。自动重启进程无法证明机器已重启。

核对同一版本的记录时，摘要会省略地址、机器标识和数据标识。请分别提供两个系统的候选版记录文件。只有两个系统均已检查且每台机器有两次不同的启动记录，才会返回 0。请另行确认文件的真实性。

```sh
python tests/compatibility/reboot_report.py --version 2.0.0-rc.1 ../windows-rc.json ../linux-rc.json
```

## 三个试点的记录

将文件保存在仓库外。为服务站点、媒体和目录分配不同的匿名编号，填写授权和检查凭证编号、约定的 RTO 和 RPO（秒）、UTC 开始日期、连续 30 天的每日报告编号。每天记录未解决的严重错误、已确认数据的损失和无法解释的遗漏。核对后才能填写零。

将旧记录转入新模板，在 `actual_rto_seconds` 和 `actual_rpo_seconds` 中填写实际测量值。两项都应符合约定的上限。请为每个项目模板中的四项检查分别提供凭据。

```bash
python tests/compatibility/pilot_readiness.py --template ../pilots.json
python tests/compatibility/pilot_readiness.py --check ../pilots.json
```

必须有一次提交或发布的验证结果，整个期间不得有损失和遗漏，结束时不得有未解决的严重错误。空模板无法通过。团队需核实授权和凭证并决定是否发布。

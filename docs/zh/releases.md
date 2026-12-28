# 源码与手册发行

## 下载内容

请在 [MDHAPS 发行页面](https://github.com/spbmolot/MDHAPS-CMS/releases)下载同一版本的所有文件。以下是 `1.3.1` 版的文件名。

| 文件                           | 用途                                                       |
| ------------------------------ | ---------------------------------------------------------- |
| `mdhaps-1.3.1.tar.gz`          | Linux 源码，含安装程序和配置示例                           |
| `mdhaps-1.3.1.zip`             | 相同内容的 Windows ZIP 包                                  |
| `manifest.json`                | Git 修订号、工具版本及每个文件的路径、大小、权限和 SHA-256 |
| `SHA256SUMS`                   | 两个源码包及清单的校验和                                   |
| `mdhaps-1.3.1-docs.zip`        | 十种语言的离线手册                                         |
| `mdhaps-1.3.1-docs.zip.sha256` | 手册校验和                                                 |

请使用带项目名称的附件。GitHub 自动生成的 Source code 包可能在内容及校验和上有所不同。安装时需联网下载依赖。离线阅读时请完整解压手册包，打开其中的 `index.html`。

## 验证下载

将对应平台的归档和 `SHA256SUMS` 下载到同一文件夹。运行安装程序前确认仓库、标签和校验和来源。校验和能发现文件损坏，但单凭校验和无法确认发布者身份。发现不匹配请停止，从同一发行版重新下载配套文件。

Linux 在下载目录执行以下命令。要一并检查三个文件，请下载两个归档和清单并运行 `sha256sum --check SHA256SUMS`。

```bash
grep -F '  mdhaps-1.3.1.tar.gz' SHA256SUMS | sha256sum --check --strict &&
  tar -xzf mdhaps-1.3.1.tar.gz
```

Windows 请使用 PowerShell。选择未使用的解压路径。

```powershell
$archive = "mdhaps-1.3.1.zip"
$expected = (Get-Content SHA256SUMS | Where-Object { $_.EndsWith("  $archive") })
if (@($expected).Count -ne 1) { throw "Missing or duplicate checksum" }
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $archive).Hash -ne $expected.Split(" ")[0]) {
    throw "SHA-256 mismatch"
}
Expand-Archive -LiteralPath $archive -DestinationPath .\mdhaps-download
```

验证后打开 `mdhaps-1.3.1` 并按[安装指南](installation.md)操作。保留清单和归档，以便回滚时恢复到程序的确切版本。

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
python tools/release/source.py build --tag v1.3.1 --output dist/candidate
python tools/release/source.py verify --tag v1.3.1 --output dist/candidate
```

构建工具对照 Git 检查两个归档的路径、文件类型、权限模式和内容。遇到链接、大小写冲突、本地环境文件和源码目录中的常见运行数据时会拒绝打包。推送前请人工审核更改。路径筛选无法发现嵌入源码的密钥。另请检查[许可与署名](licensing.md)。

## GitHub 上的检查与草稿

1. [持续集成](../../.github/workflows/ci.yml)使用 SQLite 测试升级，[回滚检查](../../.github/workflows/profile.yml)使用 PostgreSQL 并通过 nginx 访问站点。两项测试都从 `v1.0.0` 的代码开始，将数据库结构从 `026` 升级到 `028`，然后验证能否恢复到上一版本并还原其数据。如需在本地重复 SQLite 测试，请在包含发行标签的 Git 克隆仓库中运行 `python deploy/installers/recovery_drill.py --require-node-build`。
2. 在 Actions 中手动运行 [Source distribution](../../.github/workflows/distribution.yml) 测试候选版本。Linux 和 Windows 均构建并验证两种归档，解压各自平台的格式，检查安装前提并依据锁文件安装依赖。
3. 在 CI 结果中找到 `mdhaps-source-Linux`、`mdhaps-source-Windows` 和 `mdhaps-offline-manual`。构建产物保留 14 天。手动运行结束时不会创建发行版。
4. 决定发行后，才为验证过的提交推送新标签，如 `v1.3.1`。通过仓库规则保护 `v*` 标签。创建标签会再次执行 CI 及升级回滚测试。成功后另一个具备 `contents: write` 权限的作业检查清单、校验和及标签指向的提交。它将一次源码构建和单独手册构建的文件附到[未发布的草稿](https://cli.github.com/manual/gh_release_create)中。
5. 打开草稿，检查附件，在发行说明中添加迁移和回滚步骤。若上传中断，请先检查未完成的草稿。发行由维护人员发布。[向 npm 发布包](../../.github/workflows/release.yml)和[更新服务器](../../.github/workflows/deploy.yml)需分别操作。

两项测试还覆盖 `1.2.0` → `1.3.0` 以及从 `1.3.0` 升级到当前代码的过程，这两个过程都不改变数据库结构。请运行以下命令，在本地演练后者的升级和回滚，并核对内容、文件及导入来源映射。

```sh
python deploy/installers/recovery_drill.py --from-ref v1.3.0 --require-node-build
```

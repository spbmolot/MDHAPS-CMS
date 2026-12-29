# 开发与部署插件

## 从两个示例开始

独立的 `core/plugin-host` 进程加载 JavaScript 和 Python 模块，处理来自 API 的请求。加载的模块以服务账号权限执行。启动服务前请审核源码及依赖。使用有标准 `post` 内容类型的测试站点。

1. 在仓库根目录安装依赖并激活 Python 环境。在私密终端为实验环境随机生成 `PLUGIN_HOST_SECRET`，例如运行下方命令。通过环境变量将结果传给两个进程。不要将密钥提交到仓库或写入日志。

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

2. 在 API 环境中设置 `PLUGIN_HOST_URL=http://127.0.0.1:8030`。两项配置好后重启 API。若站点不使用插件，两项插件变量均不设置。参见[配置](configuration.md)。
3. 将两个已审核示例放入新目录。在当前终端设置 `PLUGIN_HOST_SECRET` 后从根目录执行下列 PowerShell 命令。后续运行请选择未使用过的目录。

```powershell
pnpm turbo run build --filter=@mdhaps/plugin-host
$lab = New-Item -ItemType Directory -Path ./plugin-lab
Copy-Item -Recurse examples/plugins/seo,examples/plugins/reading-time -Destination $lab.FullName
$env:PLUGINS_DIR = $lab.FullName
$env:PLUGIN_PYTHON = (Get-Command python).Source
$env:MDHAPS_API_URL = 'http://127.0.0.1:8020/api'
$env:NODE_ENV = 'development'
node core/plugin-host/dist/index.js
```

4. 在另一终端检查 `GET http://127.0.0.1:8030/health`。以管理员身份打开插件页，选择与服务器同步，再启用 `seo` 和 `reading-time`。重新加载管理后台以刷新可用功能。插件文件每次变动后重启服务并重新同步。

## 检查结果

- 保存一篇带标题的草稿，在 `body` 中写一段文字。将 `meta_title` 和 `meta_description` 留空。SEO 插件会补齐空字段并保留手动填写的文本。配置 `siteUrl` 后通过 CMS API 请求 `GET /api/ext/seo/sitemap.xml`。确认未出现草稿地址。
- Python 示例写入 `meta.reading_minutes`。将 `maxWords` 设为较小的正值，尝试保存较长文章。应出现校验错误，原版本保持不变。将限制改回零。
- 估算接口需要编辑会话。在 Bash 中将 `MDHAPS_TOKEN` 设为按 [API 指南](api.md)取得的用户访问令牌。默认阅读速度下结果为三个词、一分钟。

```bash
curl -fsS http://127.0.0.1:8020/api/ext/reading-time/estimate \
  -H "Authorization: Bearer $MDHAPS_TOKEN" \
  -H "Content-Type: application/json" -d '{"text":"One two three"}'
```

## 示例目录

`examples/plugins` 目录包含下表列出的已审核示例。每个文件夹都有 `README.md`，说明安装步骤、设置和限制。将需要的文件夹复制到 `PLUGINS_DIR`，然后按上文所述重启服务、同步并启用插件。编辑器和媒体库中的按钮在重新加载管理后台后出现，并且需要编辑权限。Python 示例使用 `PLUGIN_PYTHON` 指定的解释器运行。

| 插件                | 运行环境   | 使用位置                                      | 功能                                                                                                            |
| ------------------- | ---------- | --------------------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| `ai-assistant`      | JavaScript | 内容编辑器、翻译编辑器、媒体库                | 通过 Ollama 或兼容 OpenAI 的 API 提供翻译、改写、SEO 与 Open Graph 文本以及图片描述建议。结果由人工审核并保存。 |
| `atom`              | JavaScript | `GET /api/ext/atom/feed.xml`                  | 提供包含最新 20 篇已发布文章的 Atom 1.0 订阅源。                                                                |
| `brand-dictionary`  | JavaScript | 内容编辑器                                    | 按首选品牌术语检查文本，不修改草稿。                                                                            |
| `image-palette`     | JavaScript | 媒体库                                        | 找出图片中最常见的两种颜色，并复制为 HEX 代码。                                                                 |
| `indexnow`          | JavaScript | 发布、更新和取消发布之后                      | 通过 IndexNow 将发生变化的文章地址通知搜索引擎。                                                                |
| `json-feed`         | JavaScript | `GET /api/ext/json-feed/feed.json`            | 提供包含最新 20 篇已发布文章的 JSON Feed 1.1 订阅源。                                                           |
| `json-ld`           | JavaScript | `GET /api/ext/json-ld/post/:slug`             | 为单篇已发布文章提供 JSON-LD 格式的 schema.org Article 标记：标题、日期、作者和图片。                           |
| `markdown-export`   | Python     | 内容编辑器                                    | 将当前文章下载为 Markdown，不保存更改。                                                                         |
| `photo-redaction`   | JavaScript | 媒体库                                        | 在新的 PNG 副本上用不透明的黑色矩形遮盖所选区域。                                                               |
| `photo-studio`      | JavaScript | 媒体库                                        | 在媒体库中创建 16:9 封面、方形缩略图和 WebP 副本。                                                              |
| `reading-time`      | Python     | 保存时、`POST /api/ext/reading-time/estimate` | 为文章写入 `meta.reading_minutes`，并可限制字数。                                                               |
| `rss`               | JavaScript | `GET /api/ext/rss/feed.xml`                   | 提供包含最新 20 篇已发布文章的 RSS 2.0 订阅源。                                                                 |
| `seo`               | JavaScript | 保存时、`GET /api/ext/seo/sitemap.xml`        | 填写文章中空白的 `meta_title` 和 `meta_description` 字段，并提供站点地图。                                      |
| `text-stats`        | JavaScript | 内容编辑器                                    | 统计每个文本字段的字数或字符数，不修改草稿。                                                                    |
| `translation-check` | Python     | 翻译编辑器                                    | 找出每个译文字段中缺失的数字和占位符。                                                                          |
| `typographer`       | Python     | 内容编辑器                                    | 预览俄语引号和破折号，不修改原文。                                                                              |
| `utm-builder`       | JavaScript | 内容编辑器                                    | 生成带 UTM 标签的推广链接，不修改草稿。                                                                         |
| `watermark`         | JavaScript | 媒体库                                        | 在媒体库中保存带签名的 WebP 副本，原图保持不变。                                                                |

## 编写插件

JavaScript 入门可运行交互式生成器。它会在当前工作目录创建新目录。审核后将该目录复制到 `PLUGINS_DIR`。类型见 `packages/plugin-api`，实现见 `examples/plugins/seo`。

```bash
pnpm --filter create-cms-plugin build
node packages/create-cms-plugin/dist/index.js
```

Python 插件请创建名为 `title-check` 的文件夹，包含以下两个文件。文件夹名必须与 `slug` 一致。选用已安装插件依赖的解释器。

`plugin.json`

```json
{
  "name": "Title check",
  "slug": "title-check",
  "version": "1.0.0",
  "runtime": "python",
  "main": "index.py"
}
```

`index.py`

```python
def check(draft, ctx):
    title = draft["fields"].get("title") or ""
    if draft["contentType"] == "post" and len(title.strip()) < 3:
        ctx.reject("A longer title is required.")

hooks = {"content.beforeSave": check}
```

分别测试两个字母的标题和较长标题。首次保存应失败并返回 `422`。保存前钩子可为 `fields` 和 `meta` 返回替换值。替换时保留无关的值。`slug` 和 `status` 由 API 管理。钩子在保存事务内执行，应快速完成。提交后独立运行的集成请用 [Webhook](api.md)。

## 打包和批准版本

1. 打包前审核源码，校验过程会执行模块。工具默认使用 `examples/plugins`，用 `--source` 可指定其他父目录。额外脚本和数据请在 `releaseFiles` 中明确列出。凭据不得放进压缩包。

```bash
python core/plugin-host/package_plugin.py plugin-reading-time-v1.0.0
python core/plugin-host/test_package.py
```

2. 对于已签名的 GitHub 发行包，解压前验证校验和、签发者和工作流身份。替换为可信仓库和版本。请在包含三个已下载文件的目录执行。

```bash
repo=spbmolot/MDHAPS-CMS
tag=plugin-reading-time-v1.0.0
sha256sum -c "$tag.zip.sha256"
cosign verify-blob --bundle "$tag.zip.bundle" \
  --certificate-identity "https://github.com/$repo/.github/workflows/plugin-release.yml@refs/tags/$tag" \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com "$tag.zip"
```

3. 停止服务并复制验证过的文件夹。使用 `NODE_ENV=production` 时在 `PLUGINS_DIR/approved.json` 列出批准的确切版本。仅包含已审核插件。空数组禁用所有插件。列表核对标识和版本，请仅授予部署账号写权限。

```json
[{ "slug": "reading-time", "version": "1.0.0" }]
```

4. 重启、同步并启用，发布前用草稿测试。若配置的必需检查无法执行，保存可能返回 `503`。检查服务日志、已批准版本、共享密钥与解释器。回滚时一起恢复原插件目录和批准列表，再重启并同步。

## 主题和扩展的兼容性

部署前将完整清单发送至 `POST /api/themes/check-compatibility` 或 `POST /api/plugins/check-compatibility`。响应中包含版本和功能。收到 `409 extension_incompatible` 时请修正要求或选择兼容版本。下面分别是主题和插件的要求示例。

```json
{
  "requires": {
    "cms": ">=1.8.0 <2.0.0",
    "api": ">=1.8.0 <2.0.0",
    "sdk": ">=1.0.0 <2.0.0",
    "capabilities": ["content", "i18n", "forms", "previewRoutes"]
  }
}
```

```json
{
  "requires": {
    "cms": ">=1.8.0 <2.0.0",
    "api": ">=1.8.0 <2.0.0",
    "pluginApi": ">=1.2.0 <2.0.0",
    "capabilities": ["hooks", "python"]
  }
}
```

使用稳定版本 `x.y.z`。可用运算符为 `=`、`>`、`>=`、`<`、`<=`、`^` 和 `~`。用空格分隔的条件必须同时满足。仅声明对应类型列表中实际需要的功能。

```text
theme   content i18n pageBlocks forms previewRoutes menus
plugin  hooks routes adminActions contentTypes fields python settings
```

目前仍支持不含 `requires` 的旧清单和旧字段 `mdhapsVersion`、`requires.mdhaps`。升级时将约束移至 `requires.cms`，补充测试过的版本范围，提高插件版本并更新 `approved.json`。上线前在测试站验证同步和草稿保存。

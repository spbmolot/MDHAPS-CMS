# 构建与切换主题

## 选择前端

主题由 Next.js 应用和 `theme.json` 清单组成。站点进程提供页面，API 读取当前清单验证功能。在管理后台切换主题只更改配置，还需单独部署对应前端并将流量路由至该前端。

新建 Studio 站点时设置 `MDHAPS_THEME=studio`。默认值为 `default`。导入示例需要空数据库和空配置目录。升级会保留所选主题。安装程序检查 API 启用的主题，并将运行中的版本、语言和区块与清单进行核对。

| 主题    | 位置             | 本地端口 | 页面区块                                                                                               |
| ------- | ---------------- | -------- | ------------------------------------------------------------------------------------------------------ |
| Default | `themes/default` | `3010`   | `hero`, `features`, `text`, `gallery`, `stats`, `faq`, `quote`, `steps`, `pricing`, `container`, `cta` |
| Studio  | `themes/studio`  | `3012`   | `hero`, `service_grid`, `stats`, `faq`, `quote`, `steps`, `pricing`, `container`                       |

每个 `container` 的 `blocks` 列表可包含 1 至 12 个区块，并允许再嵌套一层容器。`hero` 和 `service_grid` 只能放在顶层。翻译页面也遵循同样的规则。

Default 包含博客、内容页面和搜索。Studio 提供带专家资料及咨询功能的服务目录。两者均支持十种界面语言。界面标签来自字典，译文由 CMS 提供。若界面切换语言而文章仍显示原文，请检查[翻译流程](translations.md)。

## 本地运行 Default

先在端口 `8020` 启动已初始化的 API。安装依赖后在仓库根目录执行以下命令。Windows 盘符请用大写。包脚本使用 webpack。

```bash
pnpm --filter @mdhaps/sdk build
pnpm --filter @mdhaps/theme-default dev
```

发布标准页面，打开本地化网址，检查标题、链接与媒体。向主题进程请求 `/api/theme-runtime`。其中 `theme`、`version`、`locales`、`reservedSlugs` 和 `pageBlocks` 描述实际构建版本。

- 构建前把 `NEXT_PUBLIC_API_URL` 设为面向浏览器的源地址，不带 `/api`。浏览器端代码编译后会保留此值。修改后需重新构建主题。
- 启动时将 `MDHAPS_API_URL` 设为包含 `/api` 的服务端地址。不要在浏览器设置中存放私有地址或凭据。
- 如需 Default 即时更新，在 API 中将 `THEME_REVALIDATE_URL` 指向主题的 `/api/revalidate` 接口。两个服务配置相同的私密 `REVALIDATE_SECRET`。发布时 API 会检查相邻的运行时接口。参见[配置](configuration.md)。

## 隔离试用 Studio

最快且可重复的演示可使用一次性 API 安装。激活 Python 环境，安装项目依赖，在根目录运行以下命令。测试会导入示例、运行构建后的主题，并在 Chromium 中检查真实页面。个人资料响应采用模拟数据。

```bash
pnpm --filter @mdhaps/codegen build
node examples/studio/types.mjs --check
pnpm --filter @mdhaps/theme-studio build
pnpm exec playwright install chromium
python examples/studio/smoke.py
```

持久演示请在端口 `8021` 使用空的 API 实例，数据库、配置、上传目录和密钥均独立。在 API 设置中允许浏览器来源。在另一终端从仓库根目录启动 Studio。

```powershell
$env:NEXT_PUBLIC_API_URL = 'http://127.0.0.1:8021'
pnpm --filter @mdhaps/theme-studio build
$env:MDHAPS_API_URL = 'http://127.0.0.1:8021/api'
pnpm --filter @mdhaps/theme-studio start
```

Studio 每次请求都获取内容。在 API 中将 `THEME_RUNTIME_URL` 指向 `http://127.0.0.1:3012/api/theme-runtime`，本实例不设置 `THEME_REVALIDATE_URL`。确认运行时响应标识为 Studio。将目标管理员访问令牌放入 `MDHAPS_TOKEN`。从 `core/api` 依次运行各预览命令，检查计划后再运行对应的 `--apply` 命令。在空目标上会发布六条示例记录及 54 个译本。

```bash
python -m scripts.site_bundle import ../../examples/studio/site.json --url http://127.0.0.1:8021 --content ../../examples/studio/content.json
python -m scripts.site_bundle import ../../examples/studio/site.json --url http://127.0.0.1:8021 --content ../../examples/studio/content.json --apply
python ../../examples/studio/translations.py --url http://127.0.0.1:8021
python ../../examples/studio/translations.py --url http://127.0.0.1:8021 --apply --set-source-ru
```

`--set-source-ru` 会更改整个网站的默认语言。请仅在以俄语为原文的演示站点上使用。`minimum_weeks` 表示所有语言共用的最短周期，`specialist` 指定负责人。不按周计时的服务请使用可翻译的 `duration`。

检查 `/services/house` 和 `/specialists/vera`，切换为阿拉伯语，在隔离的投递环境测试咨询表单。再次导入配置时省略 `--content` 以免与已有地址冲突。

## 开发并部署变体

1. 将现有主题复制到 `themes/` 下的新目录，排除构建产物、依赖和环境文件。使用唯一的包名及目录标识。更新清单、运行时接口、脚本与端口。确保 API 能通过 `THEMES_DIR` 访问此目录。
2. 在渲染器中实现所有声明的区块，保留应用的固定路由，更新字典。与[可视化编辑器](visual-editor.md)对比效果。根据 [API 指南](api.md)生成类型。测试移动端长译文、缺失译文及未发布的关联记录。
3. 确认不存在的 slug 返回 HTTP 404。避免将 `loading.tsx` 放在调用 `notFound()` 的路由上层，因为流式传输可能已发出 HTTP 200。不要将草稿预览响应放入公共缓存。
4. 备份站点。先在备用端口部署新渲染器，验证能力后同步切换设置和代理路由。保留原有构建及配置以供回滚。发布被拒绝可能意味着已部署的渲染器不支持请求的页面区块。

两个主题均从十种内置语言中采用站点已启用的语言。请检查主语言不带前缀的网址。缺少译文时，检查原文和 `canonical`。`hreflang` 只能列出可访问的已发布版本。将 `NEXT_PUBLIC_SITE_URL` 设为对外网址。请在发布译文前和撤下译文后对比标题及链接。

## 用生成器创建第一个网站

在仓库根目录选择服务机构 `agency`、刊物 `journal` 或带咨询表单的产品目录 `catalog`。请使用新目录。使用 JavaScript 时加 `--javascript`，仅用普通 CSS 时加 `--no-tailwind`。

```bash
pnpm --filter create-cms-theme build
node packages/create-cms-theme/dist/index.js --defaults my-site --starter agency
cd my-site
pnpm install --ignore-workspace
pnpm dev
```

通过 3000 端口打开 `/ru/services`。未配置 API 时使用本地示例，无法提交咨询。停止服务器。准备一个使用 Redis 且无需强制审核的空白测试站。在终端设置以 `/api` 结尾的 `MDHAPS_API_URL` 和临时管理员令牌 `MDHAPS_TOKEN`。访问远程服务时使用 HTTPS。

```bash
pnpm cms:check
pnpm cms:apply
```

第一条命令检查 `theme.json`、权限和冲突，不写入数据。第二条命令创建模型、译文和表单，并发布示例。请在 Git 之外保存 `.mdhaps-starter.json`，以便恢复操作或清理。移除令牌，保留 API 地址，将 `MDHAPS_SITE_URL` 设为网站的公开源地址。

```bash
pnpm lint
pnpm build
pnpm start
```

页面按请求生成。保存原设置，清空 `THEME_REVALIDATE_URL`，将 `THEME_RUNTIME_URL` 指向新版本的 `/api/theme-runtime`，并在启用主题前重启 API。通过可信代理将 `/api/public/forms/` 直接转发到 API，以便按 IP 限流。

用新地址发布一项服务。刊物请检查 `/ru/articles`，产品目录请检查 `/ru/products`。在手机上切换语言，核对标题、`canonical`、404 响应及咨询是否送达。将清单放入 API 主机的 `themes/my-site/`，启用主题并将流量切换至已验证的进程。升级时调高清单中的版本号，在切换前再次检查。

清理同一测试站时，临时恢复令牌并运行 `pnpm cms:remove`。核对跳过的条目。已修改或被引用的内容、模型、语言、表单和咨询会保留。请先准备自己的首页。

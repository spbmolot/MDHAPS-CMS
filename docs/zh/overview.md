# MDHAPS 概览

**`2.0.0-rc.1` 是候选版本。只在隔离的测试副本上使用。升级前请保留旧版代码，备份数据并验证回退流程。**

[MIT](../../LICENSE) · [GitHub](https://github.com/spbmolot/MDHAPS-CMS)

**Molotilo Digital Headless CMS** 集成了基于 FastAPI 的内容 API、基于 Next.js 的编辑工作区以及 Default 和 Studio 两个主题。您可以运营单个出版站点，也可以管理多个客户的独立安装。

[阅读手册](README.md) · [服务器安装](production.md) · [发行归档](releases.md) · [第三方声明](../../THIRD_PARTY_NOTICES.md)

## 本地运行

使用 Node.js 24.24.0、pnpm 8.15.0、Python 3.12 以及带 Compose 的 Docker 来运行 Redis。在 Windows 上，请在盘符大写的路径中打开 PowerShell。 核对本地压缩包的校验和，解压到新目录。从它的上级目录开始，确认 `package.json` 中的版本为 `2.0.0-rc.1`。

```sh
cd mdhaps-2.0.0-rc.1
node -p "require('./package.json').version"
node install.js --check
node install.js
node start.js --check
node start.js
```

按提示输入自己的管理员邮箱和密码。安装程序会创建 Python 环境，根据工作区锁文件安装软件包，设置本地配置并执行数据库迁移。使用 `node install.js --yes`、已有 Redis 或 PostgreSQL 时请参阅[自动化指南](installation.md)。不要将任何密钥放入 Git。

| 服务                   | 本地地址                                       |
| ---------------------- | ---------------------------------------------- |
| 管理后台               | [http://127.0.0.1:3011](http://127.0.0.1:3011) |
| 默认主题               | [http://127.0.0.1:3010](http://127.0.0.1:3010) |
| API 健康状况           | [健康检查](http://127.0.0.1:8020/api/health)   |
| 开发环境中的交互式 API | [OpenAPI](http://127.0.0.1:8020/docs)          |

## 从哪里开始

- [发布第一个页面](first-site.md)，在[可视化编辑器](visual-editor.md)中搭建布局并检查[译文](translations.md)。
- 添加[表单](forms.md)、[搜索](search.md)和[数据分析](analytics.md)。搜索需要 Meilisearch，数据分析需要 ClickHouse。
- 检查[链接和 SEO](seo.md)，[迁移内容](transfer.md)并管理[客户站点](fleet.md)。
- 接入[无头 CMS 客户端](api.md)，创建[主题](themes.md)并添加[插件](plugins.md)。

## 构建与验证

在已安装依赖的代码检出目录中操作，确保 PATH 中有 Python 3.12。`pnpm docs:build` 在 `dist/docs/index.html` 生成可搜索的离线手册。源码包基于 `HEAD` 中已提交的文件构建。

```sh
pnpm lint
pnpm type-check
pnpm test
pnpm build
pnpm docs:build
pnpm credits:check
pnpm release:build
pnpm release:verify
```

## 升级到 MDHAPS 2.0.0-rc.1

从 `1.3.1` 升级到 `2.0.0-rc.1` 需要执行迁移 `032`。请同时更新 API、管理后台和当前主题。PostgreSQL 中的译文比较方式将发生变化，迁移不会改写现有页面。请参阅[译文检查指南](translations.md)。

从 1.9.1 或 `2.0.0-beta.2` 升级时，请将数据库从 `031` 迁移到 `032`。候选版附带的 Default 和 Studio 主题声明的 CMS 和 API 版本范围是 `>=1.8.0 <2.1.0`。兼容性检查采用 `2.0.0` 接口约定。请针对自有主题和插件再次执行[升级前检查](releases.md)。

`maintenance/1.9` 分支提供过渡版本 `1.9.1`，可验证备份文件，数据库版本为 `031`。请将代码与站点备份一同保存。从 `2.0.0-beta.3` 升级后，数据库仍为 `032`。回滚时一起恢复相互匹配的代码和数据。

请在隔离的副本上测试候选版本。发布稳定版 2.0 前，需要取得各所有者的许可，并对每个项目观察 30 天。服务网站检查咨询和 CRM，媒体网站检查审核与发布，目录网站检查导入和搜索。发布前解决严重故障、数据丢失和无法解释的差异。1.x 的支持期限尚未确定。

更新已有站点前，请[备份站点并演练恢复](recovery.md)。[更新服务器](production.md)时，API、管理后台和当前主题应使用同一发行版。从 `1.0.1` 升级到 `1.2.0` 后，数据库修订号从 `027` 变为 `028`。新增的数据表记录了草稿与导入来源之间的对应关系。回退数据库结构会删除这些对应关系，但会保留草稿和已上传的文件。

从 `1.2.0` 升级到 `1.3.1` 后，数据库修订号仍为 `028`。请根据 `core/api/requirements.txt` 更新 API 依赖项以安装 `dnspython`。如果使用自建的导入客户端，请在预览和导入时均发送 `rights: true`。审核完成后，创建草稿时还需发送 `confirm: true`。

在[可视化编辑器](visual-editor.md)中试用成套页面模板。全局样式保存后立即应用到整个主题。使用[导入向导](transfer.md)核对网址并创建草稿，确认后再单独发布。

## 社区与许可

依据 [MIT 许可证](../../LICENSE)，MDHAPS 可以免费使用，包括商业使用。分发副本或实质性部分时保留版权及许可声明。依赖项各有其条款。参见[署名与源码仓库](../../THIRD_PARTY_NOTICES.md)。

[参与贡献](contributing.md) · [私下报告安全问题](security.md) · [翻译手册](localization.md)

# 导入与沙箱

**`2.0.0-beta.3` 尚未发布。只在隔离的测试副本上使用。升级前请保留旧版代码，备份数据并验证回退流程。**

[MDHAPS 2.0.0-beta.3](releases.md) 在按域名导入前会验证您对源站的控制权。审核内容期间，图片不会公开。请安装同一版本的 API 和管理后台。

请先备份站点，运行 `init_db.py` 应用截至 `032` 的所有迁移。使用具有 `content:write` 权限的账号打开 `/transfer`。通过域名导入还需要 `settings:manage` 权限和 Redis。暂存来自文件的图片也需要 Redis。

## 迁移权限

请仅迁移自己的网站或接受站点所有者委托的内容。与委托方确认来源、目标站点、内容和图片范围，以及副本保留时间。域名验证可以证明您拥有技术控制权。请另行核实作者授权和许可条款。请勿绕过登录、验证码、访问限制或自动下载禁令。

仅在符合以下声明时确认授权。

> 我有权转移所选内容和图片，并处理其中的个人数据。我已核实来源站点的使用条款和委托范围。

迁移在您的 MDHAPS 实例上运行。请将导出文件和报告保存在 Git 和公开目录之外。排除密码、密钥、付款信息、客户名单和多余的个人信息。还要检查照片说明和元数据。仅向参与迁移的人员开放访问权限。不再需要副本时请删除。

## 通过域名导入

输入 `example.org` 或完整安装地址，例如 `https://example.org/blog`。确认授权并选择一种验证方式。请准确复制向导提供的值。表中 `<base>` 表示安装地址，`<host>` 表示主机名，`<token>` 表示收到的验证码。验证码有效期为 15 分钟，允许尝试五次。重试前请等待 DNS 或网站缓存更新。

| 方式 | 在来源站点上执行的操作 |
| --- | --- |
| `dns` | 在 `_mdhaps.<host>` 创建 TXT 记录，值为 `mdhaps-site-verification=<token>`。 |
| `file` | 在 `<base>/.well-known/` 放置文本文件，文件名和内容须与向导显示的完全一致。 |
| `meta` | 将 `<meta name="mdhaps-site-verification" content="<token>">` 插入安装站点首页的 `<head>` 中。 |
| `wordpress` | 从向导下载 `mdhaps-ownership.php`，将其放在 `wp-content/plugins/` 中并启用插件。在“设置 → MDHAPS”输入验证码。检查 `<base>/wp-json/mdhaps/v1/ownership`。 |
| `api` | 将 `<base>/.well-known/mdhaps-verification.json` 的响应配置为 `{"proof":"<token>"}`。 |

启动验证。验证成功前，向导仅请求控制权证明。验证码过期时请重新申请。切勿共享密码、API 密钥或 DNS 访问权限。只放置您本人为本次安装申请的验证码。

文件的响应类型应为 `text/plain`，API 的响应类型应为 `application/json`。在 MDHAPS Ownership 中只粘贴验证码，然后点击 `Publish for 15 minutes`。如需撤销，请点击 `Revoke` 或停用插件。请在收到验证码后 15 分钟内开始扫描。向导会在下载前再次验证权限。即使选取的条目较少，整个订阅源也不得超过 8 MiB 和 1,000 条。

验证后请核对识别的来源。可将 WordPress 公开文章和页面的上限设为 1 至 1,000 条，或选择一个公开的 RSS、Atom 或 JSON Feed 订阅源。请输入从域名根目录开始且位于安装路径内的订阅源路径，例如 `/blog/feed/`，不要包含查询参数或片段。仅 WordPress 支持自动下载图片。识别失败时请检查路径或手动上传已获授权的导出文件。扫描结束后请移除验证信息并停用临时插件。

在 WordPress 向导中，`wp_type` 可选文章（`posts`）、页面（`pages`）或两者（默认的 `both`）。同时选择时，两类内容交替读取，共用同一个数量上限。请在 `wp_counts` (`total`, `included`, `skipped`, `remaining`) 中逐类核对来源报告的总数以及已纳入、已跳过和尚未检查的数量。如有剩余，可单选一类，或通过命令行按日期分批导出。导入订阅源时请省略此参数。

向导使用公共 HTTPS 的 443 端口，检查地址，阻止访问内部网络、登录和重定向，并遵守 `robots.txt`。每台主机每秒最多一个请求，每次扫描限五分钟，最多 240 个请求。超限时请减少选择的数量。若站点禁止下载，请向站点所有者索取导出文件。

## 分批迁移大型 WordPress 网站

在导入页面选择分批迁移 WordPress，验证您对指定安装地址（含路径）的管理权限。选择文章、页面或两者。导入图片需要 `media:write:own` 权限。先生成清单。向导每批读取 1 到 50 条公开内容，最多 10 万条，此时不创建草稿。

检查清单后，单独确认创建草稿。只有在这一步，图片才会复制到媒体库。文章发布前，上传文件的地址就可能公开。每批的修改和读取位置会一起保存，您可以关闭标签页。

每次验证最多允许 240 次请求，包括检查权限和站点规则。15 分钟后或额度用完时，请重新验证同一地址。申请新验证码会替换之前的会话。网络中断或服务器重启后，打开任务，从上次保存的位置继续。如果来源清单发生变化，请重新比对。

暂停后，向导会从任务日志中选取上次的验证方式，并生成新的验证码。源网站所有者自行放置验证码，也可以撤销它。指向 WordPress 插件设置的链接不会传送验证码。请点击验证按钮。验证成功后，向导会继续收集清单或核对内容。创建草稿仍需单独确认。

上线前，对比来源、上次导入的版本和当前草稿。编辑人员的修改会保留。请检查冲突、已消失的内容和无法获取的文件。取消任务会保留文件，并区分已编辑和未编辑的草稿。网站所有者需要分别确认发布内容和切换域名。

下载内容、链接和图片明细 `report.csv`、地址映射表 `redirects.csv` 和批次汇总 `summary.json`。检查重定向循环、跳转链和缺失的目标。映射表可以提示潜在的 404 错误。发布后如需检查实际 HTTP 响应，请按指定文件名保存映射表，将示例地址替换为您的网站地址，在 `core/api` 目录中运行以下命令。

```bash
python -m scripts.wp_redirects --origin https://www.example.org --input redirects.csv --output result.csv --offset 0 --limit 100
```

每次最多检查 500 行，每秒最多发送一次请求，不跟随重定向。检查下一批时，请修改 `--offset` 并指定新的输出文件名。回滚迁移 `030` 会删除记录和断点，请先备份。

## 临时副本

每个账号在 Redis 中有一个私有空间，从域名验证成功或创建文件上传空间起保留 30 分钟。新空间会替换之前的空间。取消或过期后会删除临时副本。已经生成的草稿和已入库的媒体仍会保留。请限制服务器上对 Redis 的访问。快照和备份可能会更长时间地保留数据，也要为它们设置保留期限。

私有空间最多存放 100 张图片，总大小不超过 32 MiB，每张不超过 8 MiB 和 2,500 万像素。向导接受静态 JPEG、PNG、WebP 和 GIF 图片，并移除元数据。

审计日志记录验证方法、主机名、操作标识、事件和计数，不包含验证码和文章正文。请限制对审计日志和代理服务器日志的访问。

## 准备导出文件

对于本地文件，请在预览前确认授权。即使使用旧版客户端，调用 `/api/transfer/preview` 和 `/api/transfer/apply` 也必须传入 `rights: true`。仅在保存已审核的选项时发送 `confirm: true`。请求示例见 `examples/migration/README.md`。

文件请使用 UTF-8 编码，每次上传总大小最多 8 MiB，源记录最多 1,000 条（含跳过的记录），每个字段最多 120,000 个字符。按日期或 API 分页拆分较大的导出文件。未指定 `migration: true` 的旧版 API 仅支持 2 MiB 和 200 条记录。

服务器安装脚本将 Nginx 和 IIS 的整个请求体大小限制为 12 MiB。上传本地文件时，JSON 中的引号和换行符转义会增加请求体大小。如果服务器因请求过大而拒绝上传，即使文件本身未超过 8 MiB，也请将导出内容拆分成更小的文件。

仅导出允许分享的内容，上传前删除密钥和个人数据。向导会根据结构识别格式，并跳过能识别出的私密、受密码保护和系统专用的记录。请勿混用格式，XML 中不得包含 DTD 或实体声明。新示例位于 `examples/migration/`。

| 来源 | 保存内容 | 示例 |
| --- | --- | --- |
| [WordPress WXR](https://wordpress.org/documentation/article/tools-export-screen/) | 在“工具 → 导出”中选择文章或页面，保存为 XML。 | `examples/studio/wordpress-demo.xml` |
| WordPress REST [posts](https://developer.wordpress.org/rest-api/reference/posts/) / [pages](https://developer.wordpress.org/rest-api/reference/pages/) | 保存含 `type`、`link`、`title.rendered` 和 `content.rendered` 的 JSON 响应。 | `wordpress-rest.json` |
| [Ghost](https://ghost.org/help/exports/) · [JSON](https://docs.ghost.org/migration/custom) | 使用 `data.posts` 或 `db[0].data.posts`。优先读取 HTML。对于简化后的 Lexical、Mobiledoc 和文本，请检查卡片是否丢失。 | `ghost.json` |
| [Drupal JSON:API](https://www.drupal.org/docs/core-modules-and-themes/core-modules/jsonapi-module/fetching-resources-get) | 保存 `node--article` 或 `node--page` 的 `data`，包括 `attributes.body` 和 `path.alias`。优先选用处理后的正文。 | `drupal.json` |
| [Joomla Web Services](https://manual.joomla.org/docs/next/web-services-api/) | 使用 `/api/index.php/v1/content/articles` 返回的 `data`，需包含 `attributes.text` 或同时包含 `introtext` 和 `fulltext`。仅选择公开文章。 | `joomla.json` |
| [JSON Feed](https://www.jsonfeed.org/version/1.1/) / [RSS 2.0](https://www.rssboard.org/rss-specification) / [Atom](https://www.rfc-editor.org/rfc/rfc4287.html) | 使用含 `content_html` 或 `content_text` 的 `items`、含 `content:encoded` 的 RSS `item` 或含 `content` 的 Atom `entry`。请检查自动提取的标题和因缺少全文而采用的摘要。 | `jsonfeed.json` / `rss.xml` / `atom.xml` |
| CSV / JSON | 提供 `title` 以及 `body` 或 `content`。可用带表头的 CSV、JSON 数组或含 `items` 的对象。尽量提供旧 `url`。 | ↓ |

```csv
type,slug,title,body,excerpt
post,summer,Summer,"<p>Our garden is open.</p>",News
page,services,Services,What we do,
```

```json
[{ "type": "page", "slug": "team", "fields": { "title": "Team", "body": "About us" } }]
```

## 通过命令行导出 WordPress（可选）

在 `core/api` 目录运行命令，将示例地址替换为公开站点的根地址。仅支持通过 HTTPS 的 443 端口访问无需密码的公开文章和页面。不支持登录、代理和重定向。

```sh
python -m scripts.export_wordpress https://example.org/blog --output ../../../wp-export --media --confirm-rights --verify file
```

每次运行都必须指定 `--confirm-rights` 和 `--verify`，包括使用 `--resume` 时。选择上面的五种方法之一。按提示放置新验证码并在 15 分钟内按 Enter 键。导出完成后移除验证码。将数据存放在 Git 和网站根目录之外的私有文件夹中。长时间导出时，工具会每五分钟重新检查验证码和 `robots.txt`。导出超过 15 分钟时，请选择能持续提供验证码的方法，例如文件验证。

中断后，给原命令添加 `--resume` 即可继续。更改筛选条件或数据时请使用新目录。可用 `--types posts pages` 选择类型，`--after 2024-01-01 --before 2025-01-01` 指定 UTC 时间范围，或用 `--limit 500` 限制数量。详见 `--help`。导入内容时，可一次选择同一次导出的一个或多个 `part-*.json` 文件。向导会按编号顺序合并它们。所选文件总计不得超过 8 MiB 和 1,000 条记录。

使用 `--media` 时，工具可根据 `img src` 和 `featured_media` 从同一站点的 `wp-content/uploads` 保存 JPEG、PNG、WebP 和 GIF 图片。每个文件上限为 8 MiB、2,500 万像素。`--media-limit` 可设置为 1 至 1,000 个网址。请将 `media-map.json` 和 `media/` 放在同一目录。

## 检查和导入

1. 检查清理后的 HTML、警告和必填字段。标题和正文不能为空。系统会移除脚本、不支持的标记和不安全的链接。
2. 检查西里尔字母的转写结果和保留地址。有冲突时请选择可用名称。向导不会覆盖现有内容。
3. 即使重命名，已导入的内容也会被跳过。对于 WordPress WXR 和命令行导出的数据，如果同时提供了站点地址和记录 ID，系统会将两者组合作为固定标识。其他情况下根据旧的绝对网址匹配，网址缺失时使用内容指纹。请手动比对标记为 `changed` 的版本。
4. 导入图片需要 `media:write:own` 权限。从文件导入时，请单独选择整个导出文件夹。确认创建草稿前请核对匹配的图片。图片添加到媒体库后，任何人都可以通过网址访问，即使正文仍为草稿。
5. 每批导入 50 份选中的草稿。若目标站点发生变化，请重新预览。在 Default 中，按网址指向所选内容及之前已导入内容的链接会映射为文章路径 `/blog/slug` 或页面路径 `/slug`。其余链接请手动检查。
6. 下载 CSV 或 JSON 格式的网址报告。先审核草稿并单独发布，再配置重定向。自定义主题和 Studio 需另行检查。Studio 的页面要求提供 `blocks`，且没有博客功能。

其他文件、账号、主题、插件、评论、译文关联和设置需要单独迁移。

## 撤销授权与权利人申诉

如果您是权利人，请私下联系目标网站运营方，说明原文和副本的网址、涉及的内容、您的权利或授权、希望采取的措施和安全的回复方式。切勿在公开讨论中发布个人证件或密码。

运营方应公布联系方式。收到申诉后，停止迁移，删除临时副本，请源站管理员移除验证码，必要时撤销访问权限。核查期间限制访问有争议的页面、图片及缓存副本。核对委托范围、许可和相关日志，记录处理结果，纠正或删除涉及的副本，并私下回复。仅移除验证码无法撤销已完成的导入。

## 暂存选定的修改

在 `/sandbox` 中筛选出 1–1,000 条记录。创建副本，编辑字段或区块，对比变更路径并预览。关联的 Studio 服务仍可能显示线上数据。副本仅涵盖所选内容，不能用作完整服务器备份。

批准更改，检查目标地址，凭 `content:publish` 权限仅应用选中项。已发布记录会在线上更新，草稿仍是草稿。先解决与当前版本的冲突再重试。删除沙箱不会撤销已应用的更改。可用[修订历史](content.md)回滚。

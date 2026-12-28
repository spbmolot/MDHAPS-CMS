# 导入与沙箱

## 准备导出文件

先备份站点，再运行 `init_db.py` 应用迁移 `028`。使用拥有 `content:write` 权限的账号打开 `/transfer`。文件请使用 UTF-8 编码，每次上传总大小最多 8 MiB，源记录最多 1,000 条（含跳过的记录），每个字段最多 120,000 个字符。按日期或 API 分页拆分较大的导出文件。未指定 `migration: true` 的旧版 API 仅支持 2 MiB 和 200 条记录。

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
python -m scripts.export_wordpress https://example.org/blog --output ./wp-export --media
```

中断后，给原命令添加 `--resume` 即可继续。更改筛选条件或数据时请使用新目录。可用 `--types posts pages` 选择类型，`--after 2024-01-01 --before 2025-01-01` 指定 UTC 时间范围，或用 `--limit 500` 限制数量。详见 `--help`。导入内容时，可一次选择同一次导出的一个或多个 `part-*.json` 文件。向导会按编号顺序合并它们。所选文件总计不得超过 8 MiB 和 1,000 条记录。

使用 `--media` 时，工具可根据 `img src` 和 `featured_media` 从同一站点的 `wp-content/uploads` 保存 JPEG、PNG、WebP 和 GIF 图片。每个文件上限为 8 MiB、2,500 万像素。`--media-limit` 可设置为 1 至 1,000 个网址。请将 `media-map.json` 和 `media/` 放在同一目录。

## 检查和导入

1. 检查清理后的 HTML、警告和必填字段。标题和正文不能为空。系统会移除脚本、不支持的标记和不安全的链接。
2. 检查西里尔字母的转写结果和保留地址。有冲突时请选择可用名称。向导不会覆盖现有内容。
3. 即使重命名，已导入的内容也会被跳过。对于 WordPress WXR 和命令行导出的数据，如果同时提供了站点地址和记录 ID，系统会将两者组合作为固定标识。其他情况下根据旧的绝对网址匹配，网址缺失时使用内容指纹。请手动比对标记为 `changed` 的版本。
4. 如需复制匹配的图片，请单独选择整个导出目录，使用 `media:write:own` 权限确认上传。服务器不会访问远程网址。取消导入后，已上传的文件仍保留在共享媒体库。
5. 每批导入 50 份选中的草稿。若目标站点发生变化，请重新预览。在 Default 中，按网址指向所选内容及之前已导入内容的链接会映射为文章路径 `/blog/slug` 或页面路径 `/slug`。其余链接请手动检查。
6. 下载 CSV 或 JSON 格式的网址报告。先审核草稿并单独发布，再配置重定向。自定义主题和 Studio 需另行检查。Studio 的页面要求提供 `blocks`，且没有博客功能。

文件、用户、主题、评论、译文和设置不会自动迁移，请另行安排。

## 暂存选定的修改

在 `/sandbox` 中筛选出 1–1,000 条记录。创建副本，编辑字段或区块，对比变更路径并预览。关联的 Studio 服务仍可能显示线上数据。副本仅涵盖所选内容，不能用作完整服务器备份。

批准更改，检查目标地址，凭 `content:publish` 权限仅应用选中项。已发布记录会在线上更新，草稿仍是草稿。先解决与当前版本的冲突再重试。删除沙箱不会撤销已应用的更改。可用[修订历史](content.md)回滚。

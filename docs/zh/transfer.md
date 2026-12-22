# 导入与沙箱

## 准备小批量数据

在用户会话中打开 `/transfer`，需要 `content:write` 权限。通过 WordPress 的工具 → 导出，将文章或页面导出为 WXR 格式。`examples/studio/wordpress-demo.xml` 中有两条示例记录，即使其中一条曾在 WordPress 发布，导入后也都为草稿。还可提供 UTF-8 CSV 或 JSON 数组。

```csv
type,slug,title,body,excerpt
post,summer,Summer,"<p>Our garden is open.</p>",News
page,services,Services,What we do,
```

```json
[{ "type": "page", "slug": "team", "fields": { "title": "Team", "body": "About us" } }]
```

标题和正文不能为空，还需填写目标结构定义中的其他必填字段。每个文件小于 2 MiB，含跳过的行最多 200 条记录，每字段最多 120,000 个字符。大型导出请按日期拆分。

## 检查预览

1. 检查清理后的文本和地址。向导保留基本格式，删除属性、脚本、嵌入图片和链接目标。请手动恢复媒体和链接。作者、评论、排期、凭据和分类体系需另拟迁移计划。
2. 解决冲突，选中目标行并导入。在内容管理中确认新记录，检查译本并分别发布。若预览和导入之间目标发生变化，请重新预览。

## 暂存选定的修改

在 `/sandbox` 中筛选出 1–1,000 条记录。创建副本，编辑字段或区块，对比变更路径并预览。关联的 Studio 服务仍可能显示线上数据。副本仅涵盖所选内容，不能用作完整服务器备份。

批准更改，检查目标地址，凭 `content:publish` 权限仅应用选中项。已发布记录会在线上更新，草稿仍是草稿。先解决与当前版本的冲突再重试。删除沙箱不会撤销已应用的更改。可用[修订历史](content.md)回滚。

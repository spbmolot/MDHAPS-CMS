# SEO 审核与依赖关系图

## 发现并修正问题

用具备相应权限的用户会话打开 `/audit`，所需权限为 `content:read`、`versions:read` 和 `translations:read`。离开后首次扫描仍会继续。新扫描运行时仍可查阅上次完成的报告。判断能否安全删除页面前请等到就绪。

1. 选择语言，按标题或地址搜索。排查指向未发布记录的链接时包含草稿。分别检查链接、元数据、标题及缺失或过期的语言版本。按问题计数，数量可能超过页面数。
2. 打开来源，修正原文或译文，保存后返回。地址或可见性变动时可能需检查链接到此页的其他页面。补上缺失的目标也能修复已有链接。
3. 在 `/dependencies` 中检查入站引用、出站引用及间接受影响的页面。与获授权的编辑检查非公开修订版。删除前更改依赖页面的链接目标并验证结果。

## 后台 API

```http
GET /api/site-audit?background=true
GET /api/site-audit/status
GET /api/site-audit?background=true&group=links&page=1
GET /api/site-audit/impact/{content_id}?background=true
```

首次响应状态为 `202` 时包含进度。逐渐拉长轮询间隔，到 `ready` 或 `failed` 时停止。`generation` 变化时获取报告。若失败，请检查服务器日志并只发送一次 `refresh=true` 以完整重试。轮询时若要求刷新，可能反复重启开销很大的任务。

## 容量与限制

首次报告后各 API 进程每五秒检查一次事务日志。语言配置、站点域名、主题、结构、表单或媒体的改动，以及超大批量操作，可能触发全量扫描。缓存为各进程独享，重启后重建。审核检查已存内容，实际 HTTP 状态码、规范网址和外部链接需单独验证。

在含 100,000 条记录、十种语言的模拟数据集上，一次全量扫描用时 234 秒。持续轮询时单次编辑在 457–548 毫秒内反映到报告中。最终 32 位编辑并发测试完成 1,152 次请求，零错误，总体 p95 为 2,932 毫秒。`tests/load/large_catalog.py` 和 `tests/load/editor_scale.py` 仅可用于名称以 `mdhaps_scale_` 开头、用后可弃的本地数据库。测试结果无法保证生产环境延迟。

## 复现 1.9 演练

使用不含 `.env` 文件的独立工作副本。准备 Python 3.12、Node.js 24、pnpm、运行 Redis 所需的 Docker 和本地 PostgreSQL，确保能从搜索路径调用 `initdb`、`pg_ctl` 和 `createdb`。空出端口 65389–65393。在根目录以普通用户身份执行命令，并选择新的输出目录名。

```bash
pnpm install --frozen-lockfile
pnpm turbo run build --filter=@mdhaps/theme-default
python -m pip install -r tests/load/requirements.txt
python tests/load/scale_run.py --profile full --output measurements
python tests/load/scale_gate.py measurements/full.json
```

临时环境包含 10 万条内容和 10 种语言的 82 万条语言版本记录。先模拟 32 名编辑，再模拟 64 名编辑。每组运行三轮，每轮 30 分钟，同时访问网站、提交表单并在后台执行 SEO 审核。诊断时使用 `--profile quick`。上文旧测试的综合 p95 无法与各操作的 p95 直接比较。

32 名编辑时，每轮的 p95 上限为列表 1 秒、保存 1.5 秒、发布 3 秒。64 名编辑时记录延迟和队列增长。两组都要求错误率低于 0.1%，所有已确认的修改和提交均保留，SEO 报告为最新，处理完毕后队列为空。

## 独立的队列处理进程

默认由 API 处理搜索和主题缓存任务。要分离进程，请使用同一数据库和已配置的通道，设置 `SYNC_EXTERNAL_WORKER=true`，先在 `core/api` 下运行 `python -m scripts.sync_worker`。再在所有 API 实例上启用此选项并重启。SEO 审核仍在 API 中执行。恢复时先关闭选项并重启 API，再停止独立进程。

演练在每轮中途暂停缓存处理进程 30 秒。记录最早任务的等待时长，以及从重启到积压任务全部完成的时间。搜索和分析均已关闭。每次试点前需单独约定恢复时间目标（RTO）和可接受的数据损失（RPO）。

## 1.9 演练结果

Windows Server 2022 主机配有 36 个逻辑处理器和 63.8 GiB 内存。环境使用 PostgreSQL 17.6、Redis 7 和 Node.js 24.24.0，两个 API 进程负责编辑，一个负责读取和 SEO。下表列出三轮中每项操作最高的 p95、队列峰值和最长恢复时间。

| 编辑人数 | 列表，毫秒 | 保存，毫秒 | 发布，毫秒 | 表单，毫秒 | HTML，毫秒 | 队列 | 恢复，秒 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 32 | 190.52 | 147.61 | 172.23 | 981.48 | 5209.05 | 219 | 9.375 |
| 64 | 280.32 | 239.98 | 248.72 | 1047.34 | 5532.20 | 444 | 13.149 |

236,280 次操作中未出现错误。核对了 97,233 次修改和 1,081 次提交，未发现丢失或重复。单个客户端依次加载 HTML，不加载浏览器资源。相邻文章和相关文章的选取仍需优化。这些测量结果无法确定最大容量。

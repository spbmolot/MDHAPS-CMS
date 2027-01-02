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

再次打开 `/launch` 时，API 会重新统计有变动的内容的翻译数量。后台 SEO 审核会更新受影响的标题组和链接。各进程使用独立的本地缓存，API 每次收到请求都会重新检查权限。

在含 100,000 条记录、十种语言的模拟数据集上，一次全量扫描用时 234 秒。持续轮询时单次编辑在 457–548 毫秒内反映到报告中。最终 32 位编辑并发测试完成 1,152 次请求，零错误，总体 p95 为 2,932 毫秒。`tests/load/large_catalog.py` 和 `tests/load/editor_scale.py` 仅可用于名称以 `mdhaps_scale_` 开头、用后可弃的本地数据库。测试结果无法保证生产环境延迟。

## 在 2.0.0-rc.1 中进行混合负载测试

使用不含 `.env` 文件的独立工作副本。准备 Python 3.12、Node.js 24、pnpm、运行 Redis 所需的 Docker 和本地 PostgreSQL，确保能从搜索路径调用 `initdb`、`pg_ctl` 和 `createdb`。在根目录以普通用户身份执行命令，并选择新的输出目录名。

使用 `--mixed` 时，请按下表在 `127.0.0.1` 上预留连续的空闲端口。起始端口 `base` 由 `MDHAPS_SCALE_BASE_PORT` 指定，默认值为 65389。在 Windows 上，`--mixed --render-workers 2` 需要八个端口，因此起始端口的取值范围为 1024–65528。其他模式的取值范围均为 1024–65529。

| `--render-workers` | 端口 (`base=65389`) | 端口 (`base=41420`) | Default → API | Studio → API |
| --- | --- | --- | --- | --- |
| `0` (默认) | 65389–65394 | 41420–41425 | `base+1` | `base+1` |
| `1` | 65389–65395 | 41420–41426 | `base+6` | `base+6` |
| `2` (Linux) | 65389–65395 | 41420–41426 | `base+6` | `base+6` |
| `2` (Windows) | 65389–65396 | 41420–41427 | `base+6` | `base+7` |

如果默认端口已被占用，请在构建前设置 `MDHAPS_SCALE_BASE_PORT=41420`, `NEXT_PUBLIC_API_URL=http://127.0.0.1:41421`, `NEXT_PUBLIC_SITE_URL=http://127.0.0.1:41422`，并在同一环境中保留这些变量，直到测试结束。API 使用基础端口之后的第一个端口，网站使用再下一个端口。

测试环境会在 Docker 中启动独立的 Meilisearch 1.13.3 和 ClickHouse 24.8 实例。如需在本机运行 Meilisearch，请为 `scale_run.py` 添加 `--meili-binary` 参数，指定可信的 1.13.3 版可执行文件的绝对路径。

```bash
pnpm install --frozen-lockfile
pnpm turbo run build --filter=@mdhaps/theme-default --filter=@mdhaps/theme-studio
python -m pip install -r tests/load/requirements.txt
python tests/load/scale_run.py --mixed --profile full --output measurements
python tests/load/scale_gate.py --require-mixed measurements/full.json
```

发布检查请使用 `--require-mixed`。报告必须涵盖两个主题、搜索、访问统计和两次上线前检查的耗时，且 `preflight-2.0.0.json` 中的结果必须为 `no_blockers_found`。测试环境会先注册 `examples/page-builder/content-types.json` 中的页面结构，再创建 Studio 页面。

请核对页面成功加载次数、`/api/analytics/collect` 请求数、`204` 响应数和 ClickHouse 中的记录数。报告会区分发送失败（`view delivery`）和数据库记录不一致（`analytics reconciliation`）。两种情况都需要排查。

报告中的 `visitor_keepalive_s` 表示负载测试中连接的空闲时限。访客共用的 HTTP 客户端在连接空闲 2 秒后停止复用该连接，API 服务器在连接空闲 5 秒后将其关闭。通信超时仍为 30 秒，连接池最多容纳 100 个连接，其中空闲连接最多 20 个。评估标准不变。测试不重试 `POST` 请求，并统计所有发送尝试和未送达的页面浏览事件。

在每轮完整的混合测试中，每位编辑至少要保存 200 次。每位读者每四次请求中有一次访问 Studio。每次模拟浏览都有唯一标识符。即使总数一致，与 ClickHouse 逐条核对也能发现遗漏和重复。最后，测试会分别打开十种语言的已发布文章。重新验证时，请将 `preflight-2.0.0.json`、`public-read.json` 和 `full.json` 放在同一目录中。

请将三个文件原样保存在同一目录中。`full.json` 中的 `evidence_sha256` 字段将测量结果与本次测试关联。`--require-mixed` 检查会拒绝缺少数据的旧版报告和来自不同测试的文件。请对比站点队列的 `recovered_s` 与搜索队列的 `search_recovered_s`。两者都表示处理完重启时积压的任务所需的时间。`mode_polls` 按 SEO 审核模式统计状态查询的响应次数。

测试环境包含 100,000 篇文章、十种语言的 820,000 条译文，以及一个使用区块的 Studio 附加页面。先模拟 32 名编辑，再模拟 64 名编辑。每组进行三轮测试，每轮 30 分钟，并发读者数依次为 1、10 和 50。搜索、分析、表单提交和后台 SEO 审核同时运行。调试时请使用 `--profile quick`。

每轮测试要求列表和保存的 p95 不超过 1 秒，发布不超过 3 秒，各主题的 HTML 加载、搜索和表单提交分别不超过 1.5 秒。每类操作的错误率均须低于 0.1%。请核对 ClickHouse 计数和搜索索引，确认所有已确认的修改和表单提交都已保留，SEO 报告是最新的，所有队列在处理完毕后均已清空。

先用三个 API 进程进行测试。两个进程处理编辑人员的请求，第三个进程处理其余请求。再增加两个 Uvicorn 进程，重复测试以便对比。我们在 Windows 测试环境中发现，共享同一端口的两个进程曾停止接受新连接。因此，在 Windows 上使用此模式时，每个主题都有独立的进程和端口。Linux 上的两个进程仍共用一个端口。

只有 Next.js 服务端请求通过 `MDHAPS_API_URL` 切换 API 地址。浏览器请求、公共 API、表单、搜索、分析、SEO 和后台任务进程的配置保持不变。每个新增进程最多需要十个 PostgreSQL 连接。请对比报告中的 `render_listener_workers`、`render_workers` 和 `api_processes`。安装程序默认启动一个 Uvicorn 进程。

发布前，GitHub 使用 `--render-workers 2` 运行混合负载测试。两种配置采用相同的性能阈值。

```bash
python tests/load/scale_run.py --mixed --render-workers 2 --profile full --output measurements-split
python tests/load/scale_gate.py --require-mixed measurements-split/full.json
```

## 独立的队列处理进程

默认由 API 处理搜索和主题缓存任务。要分离进程，请使用同一数据库和已配置的通道，设置 `SYNC_EXTERNAL_WORKER=true`，先在 `core/api` 下运行 `python -m scripts.sync_worker`。再在所有 API 实例上启用此选项并重启。SEO 审核仍在 API 中执行。恢复时先关闭选项并重启 API，再停止独立进程。

演练在每轮中途暂停缓存处理进程 30 秒。记录最早任务的等待时长，以及从重启到积压任务全部完成的时间。每次试点前需单独约定恢复时间目标（RTO）和可接受的数据损失（RPO）。

## 1.9 演练结果

Windows Server 2022 主机配有 36 个逻辑处理器和 63.8 GiB 内存。环境使用 PostgreSQL 17.6、Redis 7 和 Node.js 24.24.0，两个 API 进程负责编辑，一个负责读取和 SEO。下表列出三轮中每项操作最高的 p95、队列峰值和最长恢复时间。

| 编辑人数 | 列表，毫秒 | 保存，毫秒 | 发布，毫秒 | 表单，毫秒 | HTML，毫秒 | 队列 | 恢复，秒 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 32 | 190.52 | 147.61 | 172.23 | 981.48 | 5209.05 | 219 | 9.375 |
| 64 | 280.32 | 239.98 | 248.72 | 1047.34 | 5532.20 | 444 | 13.149 |

236,280 次操作中未出现错误。核对了 97,233 次修改和 1,081 次提交，未发现丢失或重复。单个客户端依次加载 HTML，不加载浏览器资源。相邻文章和相关文章的选取仍需优化。这些测量结果无法确定最大容量。

## 上线前检查

在隔离副本上以管理员身份打开 2.0 候选版的 `/launch`。检查每个来源和类型最近一次未取消的 WordPress 迁移、媒体、链接、译文、表单版本、投递、审批、主题和插件兼容性、队列及人工检查。打开相应页面修复后重新检查。请人工测试重定向，为每个在用表单版本提交测试请求并确认收件，检查客户权限并恢复备份。

只有超级管理员可以确认人工检查、记录所有者同意的警告例外或撤销决定。请另存证明并填写类似 `QA-123` 的凭证编号。必须修复阻止上线的问题。变更后重新核对决定。日志仅记录操作员的声明，不能独立核实授权。

下载客户 HTML 报告。报告包括时间、版本、状态和数量，不含内部链接、表单内容、日志或凭证编号。分享前请检查文件。上线、发布和切换域名均需单独操作。

默认情况下，`POST /api/launch/decisions` 会保存决定并返回 `204`，响应正文为空。添加 `?include_report=true` 后，服务器会立即返回更新后的报告，状态码为 `200`。如果服务器返回 `409`，请重新打开报告，确认相关条目的当前状态后再做决定。

## 何时重新检查上线条件

更换接收方后，使用每个受影响的表单版本发送一次测试提交并确认对方收到。未连接的渠道会阻止检查通过。更改 WordPress 页面地址或主题后，请在浏览器中重新测试重定向。角色或分配关系发生变化后，请以客户身份检查访问权限。如果在 `/launch` 确认时返回 `409`，请刷新报告并重新检查相关项目。

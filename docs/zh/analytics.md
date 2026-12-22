# 数据分析与编辑建议

## 连接 ClickHouse

`CLICKHOUSE_HOST` 为空时不采集数据。若 API 在宿主机本地运行，ClickHouse 在 Docker 中运行，创建容器前请在 Compose 进程的环境变量 `CLICKHOUSE_PASSWORD` 中设置专用密码。ClickHouse 启动时需要此密码，Redis 和 Meilisearch 无需它也能启动。通过环境或根目录中不纳入版本管理的 `.env` 文件传入密码。在项目根目录启动服务。

```sh
docker compose up -d clickhouse
docker compose ps clickhouse
curl http://127.0.0.1:8123/ping
```

将以下设置加入 `core/api/.env`。把示例密码替换为传给容器的值。应用和 Compose 读取各自的配置文件。为每个隔离站点分配独立的数据库和账号。重启 API。

```dotenv
CLICKHOUSE_HOST=127.0.0.1
CLICKHOUSE_PORT=8123
CLICKHOUSE_USER=mdhaps
CLICKHOUSE_PASSWORD=replace-with-the-same-secret
CLICKHOUSE_DATABASE=mdhaps_analytics
ANALYTICS_RETENTION_DAYS=365
ANALYTICS_FLUSH_SECONDS=5
```

数据库账号需有创建库表、更改结构及读写权限。API 在连接时准备 `page_views`、`search_queries` 和 `form_events`。若 API 位于另一网络，请配置其进程可访问的主机。限制对 ClickHouse 的直接访问。

## 检查事件采集

1. 在普通浏览器打开已发布文章，在网络面板查找 `POST /api/analytics/collect` 和 HTTP 204。事件分批入库，收到 204 并不表示已成功写入记录。
2. 凭 `analytics:read` 权限登录，等待一个写入周期后打开数据分析。在概览和最近 30 分钟的活动中检查路径、语言和时间。
3. 在公开站点[搜索](search.md)已知不存在的短语。只计入第一页结果，排除可访问草稿的搜索。要检查漏斗，请打开已发布的[表单](forms.md)，将焦点移入某个字段并发送测试请求。

## 使用建议

概览包含今天。建议将完整的 UTC 日与此前等长时段比较。修改内容前请打开建议并检查对应的数据行。服务器按规则生成建议，无需调用语言模型。每个板块最多显示一条建议，绝不自动发布更改。

| 信号 | 检查内容 |
| ------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| 至少两次提交来自已知站内路径 | 找出打开表单前的最后一个页面。比较提交率和提交量。另行核实销售成果。 |
| 基准浏览量至少为 10，降幅至少 25% | 检查页面可用性、网址更改、季节因素及两个时段的采集覆盖情况。 |
| 至少三次搜索无结果 | 检查语言和索引健康状况。考虑将读者用语加入内容。 |
| 待处理的语言版本至少有五次浏览 | 打开[翻译中心](translations.md)检查缺失或变动的文本。 |
| 浏览至少十次且 90 天未修改 | 检查文章中的日期、价格、联系方式和链接。 |
| 至少三次未完成的尝试最后停在同一字段 | 检查标签、必填状态和移动端输入。仅凭最后的焦点无法判断离开原因。 |

签发令牌算作打开表单。首次聚焦字段或提交即视为开始。每次尝试有 30 分钟窗口。后续删除或标为垃圾的提交仍计入事件统计，数字可能与当前收件箱不同。

内容建议需要 `content:read`，翻译还需要 `translations:read` 和 `versions:read`。打开构建器需要 `forms:manage`。目录匹配最多覆盖 500 条热门路径及 500 个路径和语言组合。若使用自定义网址结构，请检查 `core/api/app/services/insights.py` 中的规则。

## 周报与 API

在 `/analytics?tab=weekly` 打开周报选项卡。若安装在 `/admin` 下，请加上该前缀。选定周次，通过打印功能保存为 PDF。从周一 01:00 UTC 开始，API 归档上周一至周日的数据。临时失败后五分钟重试。快照存于站点主数据库，迟到的事件不会更改已归档的报告。

保留期内最多提供 12 个已结束周的数据。若无快照，则根据剩余事件和当前目录重新计算，界面会标明。比较两个 30 天时段至少需含今天在内的 61 天数据。刚开始采集时实际覆盖时间可能更短。

读取请求需要身份验证。以下是路径示例。完整 API 列表见[路由参考](routes.md)。

```http
GET /api/analytics/summary?days=7
GET /api/analytics/realtime?minutes=30
GET /api/analytics/insights?days=7
GET /api/analytics/weekly?weeks_ago=0
```

## 事件缺失与隐私

- 若 API 返回 `{"enabled": false}`，检查运行中进程的配置。遇到 503 时检查端口、密码、权限和 API 日志。连接尝试至少相隔 30 秒。中断期间可查阅已归档周报。
- 每个内存缓冲区最多保存 50,000 个事件，溢出会淘汰旧事件。重启可能丢失待处理事件。认定流量下降前请确认采集连续。
- 每日访客标识按 UTC 日期轮换，同一人可能跨天重复计数，共用代理可能合并访客。系统遵循 DNT 和 GPC 信号。字段事件不含回答值。搜索词和页面标题可能含有个人信息，请限制对它们及备份的访问。

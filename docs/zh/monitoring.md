# 发行检查与值班运维

运行 `deploy/operations/monitor.py` 需要 Python 3.11+ 和 API 环境中的 `httpx`。从站点网络之外的另一台机器检查公开 HTTPS 地址。所有模式均验证证书和主机名。使用内部证书颁发机构时指定 `--ca-file /path/to/ca.pem`，该文件还需涵盖告警接收端。显式选项 `--allow-loopback-http` 仅适用于 `127.0.0.1`、`::1` 或 `localhost` 上的本地测试。

## PostgreSQL 连接池

`GET /api/health/operations` 包含 `database_pool`。若只需这部分且不探测搜索或缓存网络，请请求 `GET /api/health/operations/pool`，需要 `operations:read` 权限。SQLite 返回 `null`。直接轮询各进程或按实例和 PID 分组汇总。探测时授权也会用到数据库。若连接池耗尽，还要检查 HTTP 503 次数和 `Database pool timeout` 日志。

- `size` 是常规连接数。`in_use` 和 `peak_in_use` 包含额外连接。`waiting` 表示当前等待的客户端数。`timeouts` 累计超时失败次数。
- `acquire` 统计获取连接的全过程，包括建立连接和检查数据库可用性。`wait` 仅统计连接池满时的阻塞等待，包括取消和超时。各部分包含 `total_ms`、`max_ms` 及 `counts` 中各分桶的计数。`bounds_ms` 中的上限包含边界值。最后一桶统计超过末尾上限的值。
- 计数器属于进程。先求同一进程两次快照之差，再将不同进程中对应分桶的数值相加。由此算出的百分位数为上界。重启后另起序列。参见[负载环境聚合测试](../../tests/load/test_metrics.py)。

连接预算为 `processes × (DB_POOL_SIZE + DB_POOL_MAX_OVERFLOW)`。每个进程默认为 10 + 20。请为迁移、备份、监控和过渡期两个版本并行运行预留 PostgreSQL 容量。超过 `DB_POOL_TIMEOUT_SECONDS`（默认 30 秒）时，API 返回 503 并带 `Retry-After: 1`。重试写入前检查记录的当前版本。

## 验收检查

从发行版根目录运行。成功的 JSON 响应将 `status` 设为 `ok`。在 `checks` 中，`null` 表示成功。任一失败都会产生非零退出码。

```sh
python deploy/operations/monitor.py public --url https://cms.example.org
python deploy/operations/monitor.py accept --url https://stage.example.org
python deploy/operations/monitor.py peak --url https://stage.example.org --rps 5 --seconds 20 --concurrency 4 --p95-ms 1000
```

- `public` 检查首页、经 `/admin` 访问的情况、`/admin/login` 表单、两个 Next.js 构建的本地脚本和样式表，以及 `/api/health/ready` 和 `/api/health/editorial` 的 HTTP 状态和依赖。所有请求均用 GET。还应在浏览器中用 Playwright 验证 JavaScript 执行。
- `public` 检查成功后，`accept` 以 Cookie 会话登录，在会话刷新前后验证用户，发布一条唯一的 `post`，通过 API 和 `/blog/{slug}` 匿名读取，并在启用搜索时等待搜索结果中出现完全匹配的 slug。随后删除记录，通过 API 验证 HTTP 404 并退出登录。`MDHAPS_MONITOR_SEARCH_TIMEOUT` 设置搜索超时秒数，默认 30。请用默认主题和测试 Webhook 接收端的隔离环境。发布内容对读者可见，会触发插件并留下审计记录。仅在本次运行中通过进程密钥传入专用编辑账号的 `MDHAPS_MONITOR_EMAIL` 和 `MDHAPS_MONITOR_PASSWORD`。若看到 `verify cleanup of probe-…`，请手动检查指定的 slug。
- 在获批准的测试环境中单独运行 `peak`。按站点预期总速率及 p95 预算设置。命令交替向首页、登录表单、`/api/content/post?limit=1` 和 `/api/health/live` 发送 GET 请求。范围为每秒 1–100 次、并发 1–20 个请求、持续 1–120 秒。报告包含实际吞吐量及以毫秒计的 p50、p95 和 p99。客户端繁忙导致错过发送时机、响应为空、HTTP 状态非 200、网络错误或 p95 超出预算，均会导致检查失败。本例是对照测试，请结合实际流量和持续测试确定部署容量。

## 日常监控

由 `MDHAPS_MONITOR_OWNER` 指定的值班工程师首先响应。启用告警前配置 HTTPS 接收端并接通有效的值班渠道。工程师确认投递，通知编辑发布限制，并向服务负责人升级问题。约定升级时限，在站点之外独立跟踪漏检。

配置应保存在仓库和发行目录之外，仅监控账号可读。以下为 `/etc/mdhaps/monitor.json` 示例。Windows 用正斜杠表示绝对路径，如 `D:/Sites/mdhaps/config/.last-offsite-backup.json`。环境变量覆盖同名 JSON 字段。参数 `--url`、`--ca-file` 和 `--config` 优先级最高。

```json
{
  "MDHAPS_MONITOR_URL": "https://cms.example.org",
  "MDHAPS_MONITOR_OWNER": "ops-on-call",
  "MDHAPS_MONITOR_ALERT_URL": "https://alerts.example.org/incoming/replace-me",
  "MDHAPS_MONITOR_API_KEY": "replace-with-operations-read-key",
  "MDHAPS_MONITOR_DISK": "/var/www/mdhaps",
  "MDHAPS_MONITOR_BACKUP_MARKER": "/var/www/mdhaps/config/.last-offsite-backup.json",
  "MDHAPS_MONITOR_STATE": "/var/lib/mdhaps-monitor/incidents.json"
}
```

签发仅含 `operations:read` 权限的密钥。监控程序通过 `X-API-Key` 发送，仅用于 `GET /api/health/operations`。日常检查不需要编辑密码或备份内容访问权。`DISK` 和 `BACKUP_MARKER` 指向监控机器的文件系统。在站点服务器运行 `check`，或只读挂载数据卷和标记文件。在独立外部主机运行 `public` 并按退出码告警。本地检查可能漏掉外部路由问题。

```sh
export MDHAPS_MONITOR_CONFIG=/etc/mdhaps/monitor.json
python deploy/operations/monitor.py test-alert
python deploy/operations/monitor.py check
```

`test-alert` 向配置的接收端发送两次**真实的** POST 请求，带 `test: true`，状态分别为 `firing` 和 `resolved`。确认工程师能看到事件的开始及解除。若测试时不向外部投递，可执行 `python -m pytest tests/test_operations_monitor.py`，工作目录为 `core/api`。这会使用带临时证书的本地 HTTPS 接收端，覆盖投递失败和重试。

安排 `check --config /etc/mdhaps/monitor.json` 每分钟运行一次，避免重叠。每个站点使用独立状态文件。首次失败及恢复时接收端收到 JSON，含 `site`、`owner`、`check`、`status`、`detail`、`runbook`、`timestamp` 和 `test`。HTTP 2xx 确认投递。已接受的状态转换以原子方式记录。若接收端未响应且故障持续，下次检查会重试投递。无法访问运维指标时，该指标已有的事件仍保持未关闭状态。

## 配置调度器

运维人员可在可信机器上启用调度。两个示例只运行 `check`，通过 `--config-only` 读取私密配置文件并忽略环境覆盖。提供解释器、脚本和配置的实际路径。切勿在任务描述、单元文件或命令行中放入密码或密钥。填写[示例 JSON](../../deploy/operations/monitor.example.json) 的**副本**。启用计划前验证 `test-alert` 和 `check`。

### Linux

创建专用的系统账号及同名组 `mdhaps-monitor`，禁用交互登录。将 `/etc/mdhaps/monitor.json` 的所有者设为 `root:mdhaps-monitor`，权限设为 `0640`。允许该组穿越目录。确认服务能读取异地备份标记并运行虚拟环境中的 Python。systemd 会在 `/var/lib/mdhaps-monitor` 创建私有状态目录。在所选主机的安装根目录运行以下命令。

```sh
sudo install -m 0644 deploy/operations/mdhaps-monitor.service deploy/operations/mdhaps-monitor.timer /etc/systemd/system/
sudo systemd-analyze verify /etc/systemd/system/mdhaps-monitor.service /etc/systemd/system/mdhaps-monitor.timer
sudo systemctl daemon-reload
sudo systemctl enable --now mdhaps-monitor.timer
systemctl list-timers mdhaps-monitor.timer
sudo journalctl -u mdhaps-monitor.service -n 10
```

计时器在开机 30 秒后触发，之后在上次检查结束一分钟后触发。停止调度请执行 `sudo systemctl disable --now mdhaps-monitor.timer`。

### Windows

[mdhaps-monitor.xml](../../deploy/operations/mdhaps-monitor.xml) 模板假设安装于 `C:\Sites\mdhaps`。创建 `C:\ProgramData\MDHAPS\monitor.json`，按站点设置 `DISK` 和 `BACKUP_MARKER`，将 `STATE` 放在独立目录中，如 `C:/ProgramData/MDHAPS/state/incidents.json`。将配置文件 ACL 限制为管理员和 `LOCAL SERVICE`（SID `S-1-5-19`，只读）。授予服务标记读取权限，仅对状态目录授予修改权限。确认路径后用提升权限的 PowerShell 执行命令。

```powershell
$definition = Get-Content -Raw -Encoding UTF8 deploy/operations/mdhaps-monitor.xml
Register-ScheduledTask -TaskName 'MDHAPS-Monitor' -Xml $definition
Get-ScheduledTaskInfo -TaskName 'MDHAPS-Monitor'
```

任务每分钟运行一次。若上次检查仍在运行则跳过本次。查看 `LastTaskResult` 获取最新退出码。用 `Disable-ScheduledTask -TaskName 'MDHAPS-Monitor'` 停止调度。

## 故障响应

表中列出 `MDHAPS_MONITOR_*` 变量的后缀。阈值应为正整数。

| 检查项                           | 默认条件与值班操作                                                                                                                                                                        |
| -------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `site`                           | 从外部验证 DNS 和证书。检查代理、主题服务及当前版本的 `/_next/static/` 资源可用性。                                                                                                       |
| `admin`                          | 检查通往 `/admin`、登录表单和 `/admin/_next/static/` 的路由。若资源网址指向根路径，使用 `ADMIN_BASE_PATH=/admin` 重新构建管理后台。                                                       |
| `api`                            | 检查 API、PostgreSQL 及已应用的迁移。更新失败后保持流量暂停并执行[回滚计划](recovery.md)。                                                                                                |
| `editorial`、`redis`             | 检查 API 对 Redis 和数据库的访问。恢复会话存储并重新执行编辑服务检查。另行核实公开访问。                                                                                                  |
| `operations`                     | 检查 API、密钥权限及签发者权限。若为 401/403，检查密钥是否过期或被吊销。                                                                                                                  |
| `scheduler`                      | 发布或下线延迟达到 `SCHEDULER_LAG`（120 秒）。检查时钟、调度器数据库连接和日志。核实逾期记录的状态。                                                                                      |
| `search`、`theme`、`meilisearch` | 搜索不可用、队列达到 `QUEUE_LIMIT`（100 个任务），或最早的任务已等待 `QUEUE_AGE`（300 秒）。检查 Meilisearch、缓存重新验证路由和 API 日志，然后[检查队列并重试任务](troubleshooting.md)。 |
| `webhooks`                       | 最近一小时内出现最终失败，或待处理投递达 `WEBHOOK_LIMIT`（100 次，含重试）。查看投递历史中的接收端响应并恢复处理程序。与接收方协调重试，避免重复执行。                                    |
| `disk`                           | 卷的可用空间低于 `DISK_MIN_PERCENT`（10%）。检查文件增长及轮换，扩容并在清理前保留已验证的备份。                                                                                          |
| `backup`                         | 已验证的异地备份标记缺失、损坏、时间在未来或已满 `BACKUP_MAX_HOURS`（30 小时）。检查备份日志、时间和存储可用性，然后[重新导出并测试恢复](recovery.md)。                                   |
| `test`、`alerts`                 | 确认两次测试投递。失败时检查 TLS、接收端地址、状态写入权限及告警渠道可用性。                                                                                                              |

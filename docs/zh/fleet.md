# 管理客户站点

## 隔离客户环境

仅在代理机构的 API 上设置 `FLEET_DIR`。指定有访问控制的绝对路径，位于源码检出目录和公开上传目录之外。重启 API。注册表由单个代理机构实例管理。为每位客户分配独立的数据库、密钥、上传目录、端口、Redis 和搜索实例。不同站点的搜索索引可能重名。

1. 打开 `/sites`，使用 `admin` 或 `super_admin` 角色且具备 `users:manage` 与 `settings:manage` 权限。在品牌设置中指定机构名称、强调色和可选徽标。客户站点设计和个人偏好保持独立。
2. 选择杂志或 Studio 初始模板。为项目指定唯一代码，如 `forma-studio`。在 `sites/forma-studio/instance.json` 检查生成的端口，并私下从注册表内的 `private/forma-studio.json` 获取初始凭据。首次登录时修改密码。
3. 准备独立的 Redis。以下 PowerShell 示例假定本地端口 6388 已有可用实例，且已在指定目录新建站点。等待就绪消息，然后从控制台检查站点。

```powershell
$env:FLEET_DIR = 'D:\MDHAPS-Agency'
$site = Join-Path $env:FLEET_DIR 'sites/forma-studio'
$env:SITE_REDIS_URL = 'redis://127.0.0.1:6388/0'
$py = '.\.venv\Scripts\python.exe'
& $py deploy/installers/fleet_site.py prepare --site $site
& $py deploy/installers/fleet_site.py run --site $site --redis-url $env:SITE_REDIS_URL
```

## 委派与运维

在访问管理中新建账号，选择客户并保存分配。`fleet_client` 角色可查看分配的站点概况。编辑内容需要站点内部的独立角色。以受限客户身份登录测试，确认无法访问其他站点、备份和运维操作。

使用全部检查核实服务状态、版本、最新备份及操作历史。更新 CMS、主题或插件前备份站点，更新后核实结果。登记域名不代表拥有域名。公开上线前配置 DNS、生产进程和 TLS。每次更改域名后都要检查并应用代理配置片段。本地启动器供开发使用。参见[服务器部署](production.md)及[恢复](recovery.md)。

## 分批更新多个站点

将 `FLEET_RELEASE_DIR` 设为已验证的发布目录。检查各站点后，按更新顺序选择一至十个站点。第一批更新一个站点，第二批最多三个，第三批最多六个。每批结束后须确认才能进入下一批。站点逐个更新。如果发布文件有变化或任何检查失败，队列会在处理下一站点前停止。

站点卡片显示 CMS 版本、域名、证书和可用操作。SQLite 使用 `data/site.db`。使用 PostgreSQL 时，请分配独立的数据库和角色，在 `core/api/.env` 中设置以 `postgresql+asyncpg://` 开头的 `DATABASE_URL`，并安装 PostgreSQL 客户端工具。如果新版本修改了 PostgreSQL 迁移，请在维护窗口单独升级架构。Fleet 会在替换代码前停止。

分批更新时，Fleet 会先为当前站点创建备份并测试恢复。您也可以单独运行测试。检查涵盖数据库、媒体、配置、导入映射、搜索、登录、测试发布和表单提交。面板记录上次检查成功的时间、耗时以及检查开始时快照已生成多久。快照的年龄可用来估算可能丢失数据的时间范围。默认情况下，测试使用独立进程和临时数据库。如果启用了搜索，请在测试服务器上安装 `meilisearch`。

要在另一台服务器上测试，请将 `FLEET_RECOVERY_RUNNER` 设为可信程序的绝对路径。该程序应通过安全通道将备份传给下方第一条命令的标准输入，并且只返回该命令输出的 JSON。备份含有机密信息。公共域名需要独立的外部监测。将 `FLEET_PROBE_RUNNER` 指向一个从外部网络以同样方式运行第二条命令的程序。请换成您自己的域名。监测程序检查 HTTPS、首页、API 就绪状态和版本。结果在 15 分钟后过期。

```bash
python -I deploy/installers/fleet_recovery.py
python -I deploy/installers/fleet_probe.py --allow www.example.org
```

请使用独立的非特权账户执行恢复。恢复 PostgreSQL 时，测试机需要安装服务器工具。每个站点应保留默认目录并使用独立的密钥。即使证书是自动签发的，也应将域名的证书链放在 `tls/fullchain.pem` 中。如果进程意外中断，请在重新开始前手动检查上一个站点。

如果需要重启，请构建并启动刚刚更新的站点，然后继续验证。如果备份后表单提交记录有变化，请保存这些记录并与备份核对，在卡片上确认核对结果后新建更新组。取消操作会保留已完成的更改。Fleet 不会自动恢复旧数据库。

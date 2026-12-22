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

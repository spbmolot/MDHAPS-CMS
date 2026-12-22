# 配置与服务边界

## 各项设置的读取进程

将 API 设置放在 `core/api/.env` 或服务环境中。生产环境配置值应保存在源码包之外。修改后重启相关进程。以 `NEXT_PUBLIC_` 开头的变量对浏览器可见，构建时可能嵌入代码。绝不要将该前缀用于凭据。参见[完整变量列表](routes.md)。

| 进程 | 设置与检查 |
| ------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| API | `ENVIRONMENT`、`DEBUG`、`API_HOST`、`API_PORT`。部署时使用生产设置并关闭调试。仅绑定指定接口。 |
| API 会话 | `SECRET_KEY` 和 `JWT_SECRET_KEY`。分别独立生成至少 32 个字符的随机值。各工作进程使用相同的值。轮换时需安排重新认证。 |
| 数据 | `DATABASE_URL`、`REDIS_URL`、`CONFIG_DIR`、`UPLOADS_DIR`、`BACKUPS_DIR`。API、调度器和维护任务使用一致的绝对路径。 |
| 管理后台构建 | 生产环境的 `ADMIN_BASE_PATH` 通常为 `/admin`。将 `NEXT_PUBLIC_API_URL` 设为公开 API 源地址，同源访问时留空。任一项更改后均需重新构建。 |
| 主题运行时 | `MDHAPS_API_URL` 是包含 `/api` 的服务端网址，在 SDK 服务端配置中覆盖构建时网址。两端的 `REVALIDATE_SECRET` 必须一致，并在 API 中设置 `THEME_REVALIDATE_URL`。 |

## 本地连接示例

下例假设 API 从 `core/api` 运行，仓库的 Redis 映射到端口 6381。首次配置请使用本地安装程序。升级时保留已有密钥值。

```dotenv
DATABASE_URL=sqlite+aiosqlite:///../../data/mdhaps.db
REDIS_URL=redis://127.0.0.1:6381/0
CORS_ORIGINS=["http://127.0.0.1:3010","http://127.0.0.1:3011"]
ADMIN_ORIGINS=["http://127.0.0.1:3011"]
APPEARANCE_ORIGINS=["http://127.0.0.1:3010"]
THEME_REVALIDATE_URL=http://127.0.0.1:3010/api/revalidate
```

PostgreSQL 使用 `postgresql+asyncpg` 协议，并对网址中的凭据编码。为维护预留连接。API 连接池总上限为进程数乘以单进程的 `DB_POOL_SIZE` 与 `DB_POOL_MAX_OVERFLOW` 之和。提高限制前先监测 `GET /api/health/operations/pool`。

## 可选的 Grafana 监控

启动独立的监控服务栈前，通过环境或不纳入版本管理的环境文件将 `GF_SECURITY_ADMIN_PASSWORD` 提供给 Docker Compose。使用独立密码。Grafana 初始化新数据库时使用该密码。已安装的实例请在 Grafana 中修改密码。

```sh
docker compose -f infra/docker/docker-compose.observability.yml up -d
docker compose -f infra/docker/docker-compose.observability.yml ps
```

服务栈将端口发布到 `127.0.0.1`。在宿主机上使用 Compose 报告的端口打开 Grafana。

## 验证部署

1. 将 `ALLOWED_HOSTS` 设为实际主机名，列出可信浏览器来源，包含协议和端口。Cookie 使用一致的主机。仅接受可信代理的转发。数据库、Redis、搜索和插件宿主均不对公网开放。
2. 检查 `GET /api/health/live` 和 `GET /api/health/editorial`。登录并刷新页面，保存草稿并打开预览。断开 Redis 会影响令牌刷新、吊销和限流。开放访问前检查依赖服务健康状况。
3. 逐一启用可选的[搜索](search.md)、[数据分析](analytics.md)、[表单](forms.md)和[插件](plugins.md)。先执行实际测试操作并检查日志，再启用下一项服务。

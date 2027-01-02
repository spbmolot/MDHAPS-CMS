# API 与集成

## 读取第一页

启动 API 并在管理后台发布一篇文章。终端示例使用 Bash、curl 和本地开发端口。已部署站点使用公开 HTTPS 源地址。方法、路径和查询参数见 [HTTP 参考](routes.md)。在开发环境打开 `/docs` 查看请求和响应模型。

```bash
API=http://127.0.0.1:8020/api
curl -fsS "$API/health/ready"
curl -fsS "$API/content/post?page=1&limit=10"
```

读取 `items`，根据 `page` 逐页读取至 `pages`。使用条目的 `slug` 调用 `GET /api/content/{content_type}/{slug}`。内容类型决定 `fields` 的结构。公开读取返回已发布内容，空列表可能表示只有草稿。启用相应语言后传入 `locale=ru` 可获取本地化列表。

在 `GET /api/content/{content_type}/{slug}` 的响应中，`published_locales` 列出已有公开译文的启用语言。预览草稿时请勿依赖此字段。生成 `hreflang` 时请加上主语言，并确认各页面均可访问。

对于 `post` 和 `page`，在内容地址后加上 `?include_translation=ru` 即可一次获取原文和一种译文。只有当语言已启用且译文已发布时，才会返回包含译文 `fields` 和 `meta` 的 `published_translation` 对象。原文字段保持不变。译文缺失、尚未发布或请求使用 `draft_token` 时，不会返回此对象。

## 选择凭据

- 服务集成时，由拥有 `api_keys:manage` 权限的管理员在设置 → API 密钥中创建密钥。将只显示一次的密钥复制到服务器密钥库，设置有效期，仅授予必要的[权限](roles.md)。传入 `X-API-Key` 或 `Authorization: Bearer`。机器密钥无法管理用户或签发更多密钥。
- 用户集成时，通过 HTTPS 将邮箱和密码以 JSON 发送到 `POST /api/auth/login`。用 Bearer 方式传递访问令牌。到期时调用 `POST /api/auth/refresh`，将 `refresh_token` 使用一次，同时替换两枚令牌，并将并发刷新串行化。用 `POST /api/auth/logout` 结束会话。
- 管理后台使用 `apiFetch`（位于 `core/admin/lib/api.ts`）、会话 Cookie、Redis 和 `X-MDHAPS-Session`。按[配置说明](configuration.md)设置 `ADMIN_ORIGINS`。切勿将服务密钥嵌入浏览器代码或公开环境变量。

## 保存个人偏好设置

通过 `GET /api/auth/session/appearance` 读取 `profile_key` 和当前设置。发送 `PATCH /api/auth/session/appearance` 时仍须提供该标识、有效的浏览器会话和 `X-MDHAPS-Session: 1` 请求头，且请求来源必须受信任。若已切换账号，API 返回 `409`。

普通请求沿用原有格式。如需有条件地更新，请添加 `expected` 对象，填写本次要修改的所有字段（`accent_color`、`theme`、`locale`）的原值，不要添加其他字段。每项设置的值都可以是 `null`。例如，只把主题从 `light` 改为 `dark` 时，`expected` 应为 `{"theme":"light"}`。

API 以原子方式比较并保存这些值。只要有一项不匹配，就会返回 `412`，所有字段均保持不变。为支持条件重试，请先更新 API，再更新各个用户界面。

## 写入草稿并避免覆盖他人的编辑

使用具有标准 `post` 结构的测试站点。将具备 `content:read` 和 `content:write` 权限的密钥加载到 `MDHAPS_API_KEY`。选择唯一地址。创建请求只执行一次。

```bash
curl -fsS "$API/content/post" \
  -H "X-API-Key: $MDHAPS_API_KEY" -H "Content-Type: application/json" \
  -d '{"slug":"integration-demo","status":"draft","fields":{"title":"First draft","body":"<p>Hello</p>"}}'
curl -fsS "$API/content/post/integration-demo" -H "X-API-Key: $MDHAPS_API_KEY"
```

1. 读取 `version`，作为 `expected_version` 放入 `PUT /api/content/post/integration-demo` 的 JSON 请求体中。用读到的值替换下方示例版本。

```json
{ "expected_version": 1, "fields": { "title": "Revised draft" } }
```

2. 遇到 `409` 保留本地编辑，获取最新内容并解决冲突后重新提交。遇到 `422` 检查必填字段、结构约束及插件校验。遇到 `401` 或 `403` 检查凭据有效性和权限。
3. 发布需要 `content:publish`。调用 `POST /api/content/post/integration-demo/publish` 时在查询字符串中传入 `expected_version`。如需审批，请使用管理后台的编辑流程。在不带凭据的情况下验证公开结果。

## GraphQL 与 TypeScript

只读 GraphQL 结构随启用的内容类型生成。用单数字段配合 `slug` 读取单条记录，用 `postList` 读取集合。即使收到 HTTP 200 也要检查 `errors` 数组。写入使用 REST。生产环境禁用内省。

```bash
curl -fsS "$API/graphql" -H "Content-Type: application/json" \
  -d '{"query":"{ postList(page: 1, limit: 10, sort: \"slug\") { total pages items { slug status } } }"}'
```

在使用 `@mdhaps/sdk` 的工作区 TypeScript 项目中，基础网址包含 `/api`。为每个用户会话单独创建客户端以隔离凭据。

```ts
import { createClient } from '@mdhaps/sdk';

const client = createClient({ apiUrl: 'http://127.0.0.1:8020/api' });
const page = await client.getContent('post', { page: 1, limit: 10 });
console.log(page.items.map((post) => post.slug));
```

将 `MDHAPS_API_KEY` 设置为具有 `content_types:read` 权限的密钥后，从根目录生成字段类型。结构或插件变动后请重新生成，并在使用这些类型的应用中执行类型检查。

```bash
pnpm --filter @mdhaps/codegen build
node packages/codegen/dist/index.js --api-url "$API" --out mdhaps-types.d.ts
```

## 验证与处理 Webhook

1. 注册 HTTPS 接收端，从 `GET /api/webhooks/events` 选择事件（如 `content.published`），妥善保管订阅密钥。启用业务操作前使用 `POST /api/webhooks/{webhook_id}/test` 测试。
2. 验证 `X-Webhook-Signature` 时，将解析后的 JSON 按 Python 的键排序和默认格式序列化。发送方对该形式签名。严格复现 `core/api/app/core/webhooks.py` 中的代码，包括转义和空格。拒绝签名缺失或无效的请求。

```python
import hashlib
import hmac
import json

def valid(body: bytes, secret: str, signature: str) -> bool:
    payload = json.dumps(json.loads(body), sort_keys=True).encode("utf-8")
    expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, expected)
```

3. 按订阅和 `X-Webhook-Event-ID` 去重。将事件持久化后再返回 `2xx` 响应，耗时操作异步处理。在 `GET /api/webhooks/{webhook_id}/deliveries` 检查投递尝试。确保同一事件重复抵达时重试仍安全。

`blocks` 字段中的区块可包含由 32 位小写十六进制字符组成的 `_block_id`。编辑、移动、导出和导入时应保留该值。关联译文应传入相同的标识符，副本应使用新标识符。同一记录或同一译文内的标识符不能重复。

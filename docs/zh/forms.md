# 表单、销售线索与消息投递

## 创建咨询表单

1. 凭 `forms:manage` 权限打开 `/forms`。在 Studio 中至少发布一项服务和一位专家。选择咨询模板并保留 `consultation` 以自动链接。无目录的站点可用反馈模板。保存后地址固定。
2. 拖动或用箭头排列字段。将电话字段设为受上方联系选项控制。选择电子邮件时只应显示邮箱字段。删除选项前更新依赖规则。逐语言核对标签、必填字段及同意声明。
3. 在预览中测试所有分支。预览不计浏览量，也不生成线索。启用接收提交并保存。从公开站点打开表单，用虚构数据实际提交测试。确认结果不含隐藏字段的回答。

取消发布最后一项服务或最后一位专家前，请先查看编辑器中的警告。必填列表没有可选项时，访客会看到原因说明。可另行发布不依赖这些列表的 `contact` 表单，提供其他联系方式。重新发布目录条目后刷新页面即可。

Studio 会显示所选服务的周期。如果从服务页面进入表单时周期发生了变化，访客会同时看到前后两个周期。提交的记录会保留所选服务展示的条款和版本号。自定义客户端应将所选项的签名值 `offer.token` 放入 `offers.<key>.current`，如有 `offer.previous.token`，还应将其放入 `offers.<key>.previous`。请将 `<key>` 替换为字段键名。24 小时后需重新获取表单。

显示链接时可以使用空值 `link_service=`，或用 `link_service=house` 仅请求一项服务。显示完整表单时请省略此参数。没有 `offers` 的旧版主题仍能提交请求，但不会保存当时显示的服务条款。

## 附件与权限

每个表单最多可有两个文件字段，各接受一个不超过 5 MiB 的 PDF、JPEG 或 PNG。图片上限为 2500 万像素。上传文件随站点数据保存，需通过受保护的线索接口下载。文件校验不包括病毒扫描。请限制备份访问权限并制定删除策略。

具有 `leads:manage` 权限的人员可筛选提交记录、下载附件、更新状态、添加备注、重试投递和删除线索。即使后来修改表单，已保存的线索仍保留提交时的标签、可见字段、语言和同意详情。

## 接入渠道

| 渠道     | 服务器设置                                                                                                                               |
| -------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| 电子邮件 | `FORM_SMTP_HOST`、`FORM_SMTP_PORT`、`FORM_SMTP_SECURITY`、`FORM_SMTP_USERNAME`、`FORM_SMTP_PASSWORD`、`FORM_EMAIL_FROM`、`FORM_EMAIL_TO` |
| Telegram | `FORM_TELEGRAM_BOT_TOKEN`, `FORM_TELEGRAM_CHAT_ID`                                                                                       |
| CRM      | `FORM_CRM_URL`, `FORM_CRM_TOKEN`                                                                                                         |

在服务器设置中配置 `FORM_ADMIN_URL` 及所需渠道。重启 API，向获准的测试收件人试发。重试前检查投递历史。若 CRM 已确认请求但响应丢失，请先核对线索标识。在[数据分析](analytics.md)中比较浏览量、字段填写进度和完成提交数。

## 目录与条款确认

每次请求最多返回 50 个选项。系统会按访客语言搜索已发布的标题，也可以按网址别名搜索。将示例中的 `version` 替换为表单版本。搜索专家时使用 `kind=specialist`。将 `next_cursor` 原样作为 `cursor` 传递。更改搜索词后从头开始。

```http
GET /api/public/forms/consultation/options?locale=fr&kind=service&version=1&q=maison
```

发送 `catalog_version=2`，并为选中的每项服务和每位专家提交带签名的值。收到 `409 offer_changed` 时，展示 `detail.option.offer` 中的新旧条款。访客同意后再发送两个签名和 `offers.<key>.confirmed=true`。如果没有对比信息，请重新加载表单。如果提交后工期从 12 周改为 16 周，咨询记录仍保留 12 周。

## 将条款发送到 CRM

默认的 `v1` 会发送回答，不含附件。使用 `v2` 时应填写表单字段的准确键名。`lead.created` 事件保留 `id`、`locale` 和 `form_version`。`values` 只包含允许发送的回答，`offers` 则包含已确认的名称、工期和版本。列表为空时两项内容均为空。文件、签名、旧条款和内部备注均不会发送。

```dotenv
FORM_CRM_EVENT_VERSION=v2
FORM_CRM_FIELDS=service,specialist,email
FORM_CRM_IDEMPOTENT=false
```

HTTPS 接收方必须在同一事务内保存咨询记录和唯一键 `Idempotency-Key`，该键的值等于 `id`。再次收到同一请求时应返回成功，且不增加记录。请先模拟响应丢失并验证结果，再启用 `FORM_CRM_IDEMPOTENT=true`。

默认情况下，结果不确定时会暂停发送，状态为 `reconcile`。在 CRM 中查找咨询卡片上的 ID。如果已有记录，请确认已收到。只有核实记录不存在后才允许重发。如有疑问，请保留待核对状态。修改地址或设置可能导致无法重发。

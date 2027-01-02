# واجهة API والتكاملات

## قراءة الصفحة الأولى

شغّل API وانشر مقالة من لوحة الإدارة. تستخدم أمثلة الطرفية هذه Bash وcurl ومنفذ التطوير المحلي. على موقع منشور استخدم أصل HTTPS العام. تجد الطرق والمسارات ومعلمات الاستعلام في [مرجع HTTP](routes.md). افتح `/docs` في بيئة التطوير لاستعراض نماذج الطلبات والردود.

```bash
API=http://127.0.0.1:8020/api
curl -fsS "$API/health/ready"
curl -fsS "$API/content/post?page=1&limit=10"
```

اقرأ `items` وتابع `page` حتى `pages`. استخدم قيمة `slug` للعنصر في `GET /api/content/{content_type}/{slug}`. يحدد نوع المحتوى بنية `fields`. تعيد طلبات القراءة العامة المواد المنشورة. قد تعني القائمة الفارغة وجود مسودات فقط. للحصول على قائمة بلغة محددة مرّر `locale=ru` بعد تفعيل تلك اللغة.

يسرد الحقل `published_locales` في استجابة `GET /api/content/{content_type}/{slug}` اللغات النشطة ذات الترجمات المنشورة. لا تعتمد عليه في معاينة المسودات. أضف اللغة الرئيسية إلى `hreflang` وتأكد من إمكان فتح كل صفحة.

للحصول على الأصل وترجمة واحدة في طلب واحد، أضف `?include_translation=ru` إلى عنوان المحتوى من نوع `post` أو `page`. يحتوي الكائن `published_translation` على `fields` و`meta` للترجمة المنشورة بلغة نشطة فقط. تظل الحقول الأصلية كما هي. لا يظهر الكائن إذا كانت الترجمة مفقودة أو غير منشورة أو إذا استُخدم `draft_token` في الطلب.

## اختيار بيانات الاعتماد

- للخدمات ينشئ مسؤول لديه `api_keys:manage` مفتاحًا في الإعدادات ← مفاتيح API. انسخ السر مرة واحدة إلى مخزن أسرار الخادم وحدّد تاريخ انتهاء وامنح [الصلاحيات](roles.md) اللازمة فقط. أرسل `X-API-Key` أو `Authorization: Bearer`. لا يستطيع مفتاح الخدمة إدارة المستخدمين أو إصدار مفاتيح أخرى.
- لتكامل المستخدم أرسل البريد وكلمة المرور بصيغة JSON إلى `POST /api/auth/login` عبر HTTPS. أرسل رمز الوصول بصيغة Bearer. عند انتهاء صلاحيته استخدم `POST /api/auth/refresh` مع `refresh_token` مرة واحدة واستبدل الرمزين معًا ونفّذ عمليات التحديث المتزامنة بالتتابع. أنهِ الجلسة عبر `POST /api/auth/logout`.
- تستخدم لوحة الإدارة `apiFetch` من `core/admin/lib/api.ts` وملفات تعريف ارتباط الجلسة وRedis و`X-MDHAPS-Session`. اضبط `ADMIN_ORIGINS` كما في [الإعدادات](configuration.md). لا تضمّن مفاتيح الخدمات في شفرة المتصفح أو متغيرات البيئة العامة.

## حفظ تفضيلات الملف الشخصي

اقرأ `profile_key` والتفضيلات الحالية باستخدام `GET /api/auth/session/appearance`. يظل طلب `PATCH /api/auth/session/appearance` مشروطًا بهذا المفتاح وجلسة متصفح صالحة ومصدر مسموح به والترويسة `X-MDHAPS-Session: 1`. إذا تغيّر الحساب، تعيد واجهة API الرمز `409`.

يبقى تنسيق الطلب العادي كما هو. للتحديث المشروط، أضف كائن `expected` بالقيم السابقة لجميع الحقول التي تغيّرها فقط (`accent_color` و`theme` و`locale`). يمكن أن تكون قيمة أي تفضيل `null`. إذا غيّرت المظهر وحده من `light` إلى `dark`، فاجعل قيمة `expected` هي `{"theme":"light"}`.

تتحقق واجهة API من القيم وتحفظها في عملية ذرية واحدة. إذا اختلفت أي قيمة، تعيد الرمز `412` من دون تغيير أي حقل. حدّث واجهة API أولًا ثم واجهات المستخدم لدعم إعادة المحاولة المشروطة.

## كتابة مسودة مع الحفاظ على تعديلات الآخرين

استخدم موقعًا تجريبيًا بمخطط `post` القياسي. ضع مفتاحًا له صلاحيتا `content:read` و`content:write` في `MDHAPS_API_KEY`. اختر عنوانًا فريدًا. نفّذ طلب الإنشاء مرة واحدة.

```bash
curl -fsS "$API/content/post" \
  -H "X-API-Key: $MDHAPS_API_KEY" -H "Content-Type: application/json" \
  -d '{"slug":"integration-demo","status":"draft","fields":{"title":"First draft","body":"<p>Hello</p>"}}'
curl -fsS "$API/content/post/integration-demo" -H "X-API-Key: $MDHAPS_API_KEY"
```

1. اقرأ `version`. استخدمه كقيمة `expected_version` في متن JSON لطلب `PUT /api/content/post/integration-demo`. استبدل رقم الإصدار الوارد في المثال أدناه بالقيمة المقروءة.

```json
{ "expected_version": 1, "fields": { "title": "Revised draft" } }
```

2. عند `409` احتفظ بالتعديلات المحلية واجلب أحدث محتوى وعالج التعارض قبل إعادة الإرسال. عند `422` تحقق من الحقول الإلزامية وقيود المخطط وتحقق الإضافات. عند `401` أو `403` افحص صلاحية بيانات الاعتماد والأذونات.
3. يتطلب النشر `content:publish`. عند استدعاء `POST /api/content/post/integration-demo/publish` مرّر `expected_version` في سلسلة الاستعلام. إذا لزم الاعتماد، فاتبع سير العمل التحريري في لوحة الإدارة. افحص النتيجة العامة دون بيانات اعتماد.

## GraphQL وTypeScript

يعكس مخطط GraphQL المخصص للقراءة أنواع المحتوى النشطة. استخدم الحقل المفرد مع `slug` لسجل واحد أو `postList` لمجموعة. افحص مصفوفة `errors` حتى مع HTTP 200. تجري الكتابة عبر REST. استكشاف المخطط معطّل في الإنتاج.

```bash
curl -fsS "$API/graphql" -H "Content-Type: application/json" \
  -d '{"query":"{ postList(page: 1, limit: 10, sort: \"slug\") { total pages items { slug status } } }"}'
```

في مشروع TypeScript ضمن مساحة العمل يستخدم `@mdhaps/sdk` يتضمن العنوان الأساسي `/api`. أنشئ عميلًا مستقلًا لكل جلسة مستخدم لعزل بيانات الاعتماد.

```ts
import { createClient } from '@mdhaps/sdk';

const client = createClient({ apiUrl: 'http://127.0.0.1:8020/api' });
const page = await client.getContent('post', { page: 1, limit: 10 });
console.log(page.items.map((post) => post.slug));
```

ولّد أنواع الحقول من جذر المشروع بعد ضبط `MDHAPS_API_KEY` بصلاحية `content_types:read`. أعد التوليد بعد تعديل المخطط أو الإضافات وشغّل فحص الأنواع في التطبيق المستهلك.

```bash
pnpm --filter @mdhaps/codegen build
node packages/codegen/dist/index.js --api-url "$API" --out mdhaps-types.d.ts
```

## التحقق من خطافات الويب ومعالجتها

1. سجّل مستقبِل HTTPS واختر أحداثًا من `GET /api/webhooks/events` مثل `content.published` واحفظ سر الاشتراك بسرية. استخدم `POST /api/webhooks/{webhook_id}/test` قبل تفعيل إجراءات العمل الفعلية.
2. تحقق من `X-Webhook-Signature` بالاعتماد على JSON بعد تحليله وإعادة تسلسله بمفاتيح مرتبة وتنسيق Python الافتراضي. يوقّع المرسل هذا التمثيل. طبّق الشفرة في `core/api/app/core/webhooks.py` بحذافيرها بما فيها محارف الإفلات والمسافات. ارفض الطلب عند غياب التوقيع أو بطلانه.

```python
import hashlib
import hmac
import json

def valid(body: bytes, secret: str, signature: str) -> bool:
    payload = json.dumps(json.loads(body), sort_keys=True).encode("utf-8")
    expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, expected)
```

3. امنع التكرار حسب الاشتراك و`X-Webhook-Event-ID` واحفظ الحدث تخزينًا دائمًا قبل إعادة رد `2xx` ونفّذ العمليات البطيئة بصورة غير متزامنة. افحص محاولات التسليم في `GET /api/webhooks/{webhook_id}/deliveries`. تأكد من سلامة إعادة المحاولة عند وصول الحدث نفسه مرتين.

يمكن أن يحتوي القسم في حقل `blocks` على `_block_id` من 32 خانة بالنظام الست عشري مع استخدام الأحرف اللاتينية الصغيرة. احتفظ به عند التعديل والنقل والتصدير والاستيراد. استخدم المعرّف نفسه للترجمة المرتبطة وخصّص معرّفًا جديدًا لكل نسخة. لا تكرر المعرّف داخل السجل الواحد أو الترجمة الواحدة.

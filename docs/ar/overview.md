# لمحة عن MDHAPS

[MIT](../../LICENSE) · [GitHub](https://github.com/spbmolot/MDHAPS-CMS)

يجمع **Molotilo Digital Headless CMS** بين واجهة برمجة للمحتوى مبنية على FastAPI ومساحة تحرير على Next.js وسمتين هما Default وStudio. أدِر مطبوعة واحدة أو تثبيتات مستقلة للعملاء.

[اقرأ الدليل](README.md) · [التثبيت على الخادم](production.md) · [أرشيفات الإصدارات](releases.md) · [إشعارات الجهات الخارجية](../../THIRD_PARTY_NOTICES.md)

## التشغيل المحلي

استخدم Node.js 24.24.0 وpnpm 8.15.0 وPython 3.12 وDocker مع Compose لتشغيل Redis. على Windows افتح PowerShell في مسار يبدأ بحرف قرص كبير. إذا كان لديك أرشيف المصدر فاستخرجه وتخطّ أول أمرين.

```sh
git clone https://github.com/spbmolot/MDHAPS-CMS.git
cd MDHAPS-CMS
node install.js --check
node install.js
node start.js --check
node start.js
```

أدخل بريد المسؤول وكلمة مرور تختارها عند الطلب. ينشئ المثبّت بيئة Python ويثبّت الحزم من ملف قفل مساحة العمل ويضبط الإعدادات المحلية ويطبّق ترحيلات القاعدة. راجع [دليل الأتمتة](installation.md) لاستخدام `node install.js --yes` أو مثيل قائم من Redis أو PostgreSQL. أبقِ جميع الأسرار خارج Git.

| الخدمة                         | العنوان المحلي                                 |
| ------------------------------ | ---------------------------------------------- |
| لوحة الإدارة                   | [http://127.0.0.1:3011](http://127.0.0.1:3011) |
| السمة الافتراضية               | [http://127.0.0.1:3010](http://127.0.0.1:3010) |
| سلامة API                      | [الحالة](http://127.0.0.1:8020/api/health)     |
| واجهة API التفاعلية في التطوير | [OpenAPI](http://127.0.0.1:8020/docs)          |

## من أين تبدأ

- [انشر صفحتك الأولى](first-site.md) وأنشئ التخطيطات في [المحرر المرئي](visual-editor.md) وراجع [الترجمات](translations.md).
- أضف [النماذج](forms.md) و[البحث](search.md) و[التحليلات](analytics.md). يتطلب البحث Meilisearch وتتطلب التحليلات ClickHouse.
- افحص [الروابط وتحسين محركات البحث](seo.md) و[انقل المحتوى](transfer.md) وأدِر [مواقع العملاء](fleet.md).
- اربط [عميلًا مستقلًا للواجهة](api.md) وأنشئ [سمات](themes.md) وأضف [إضافات](plugins.md).

## البناء والتحقق

استخدم نسخة عمل مثبّتة التبعيات مع Python 3.12 في PATH. ينشئ `pnpm docs:build` دليلًا محليًا قابلًا للبحث في `dist/docs/index.html`. يُبنى أرشيف المصدر من الملفات المثبّتة في `HEAD`.

```sh
pnpm lint
pnpm type-check
pnpm test
pnpm build
pnpm docs:build
pnpm credits:check
pnpm release:build
pnpm release:verify
```

لموقع قائم [انسخ البيانات احتياطيًا وجرّب استعادتها](recovery.md) قبل التحديث. عند تحديث MDHAPS من `1.0.0` إلى `1.0.1` ينتقل مخطط قاعدة البيانات من المراجعة `026` إلى `027`. التحديث من `1.0.1` إلى `1.1.0` لا يغيّر المخطط، ويبقى عند المراجعة `027`. لم يعد النظام يعدّ الترجمة قديمة إذا اقتصر التغيير على تنسيق الكتلة. لا يجهّز مشغّل التطوير خادم ويب عامًا.

## المجتمع والترخيص

استخدام MDHAPS مجاني بموجب [ترخيص MIT](../../LICENSE) بما في ذلك الاستخدام التجاري. احتفظ بإشعاري حقوق النشر والترخيص عند توزيع نسخ أو أجزاء جوهرية. تحتفظ التبعيات بشروطها الخاصة. راجع [نسب الأعمال ومستودعات المصدر](../../THIRD_PARTY_NOTICES.md).

[المساهمة](contributing.md) · [الإبلاغ بسرية عن مشكلة أمنية](security.md) · [ترجمة الدليل](localization.md)

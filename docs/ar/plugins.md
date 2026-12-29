# تطوير الإضافات ونشرها

## البدء بمثالين

تحمّل عملية `core/plugin-host` المنفصلة وحدات JavaScript وPython وتخدم طلبات API. تعمل الوحدات المحمّلة بصلاحيات حساب الخدمة. راجع المصدر والتبعيات قبل تشغيلها. استخدم موقعًا تجريبيًا بنوع المحتوى القياسي `post`.

1. ثبّت التبعيات وفعّل بيئة Python في جذر المستودع. ولّد في طرفية خاصة قيمة عشوائية لـ `PLUGIN_HOST_SECRET` للمختبر، مثلًا بالأمر أدناه. مرّر الناتج إلى العمليتين عبر بيئتيهما. لا تحفظ السر في المستودع أو السجلات.

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

2. اضبط `PLUGIN_HOST_URL=http://127.0.0.1:8030` في بيئة API. أعد تشغيل API بعد ضبط القيمتين. إذا كان الموقع يعمل دون إضافات فاترك المتغيرين دون ضبط. راجع [الإعدادات](configuration.md).
3. استخدم مجلدًا جديدًا للمثالين المُراجَعين. نفّذ أوامر PowerShell التالية من الجذر بعد ضبط `PLUGIN_HOST_SECRET` في هذه الطرفية. اختر مجلدًا غير مستخدم في كل تشغيل لاحق.

```powershell
pnpm turbo run build --filter=@mdhaps/plugin-host
$lab = New-Item -ItemType Directory -Path ./plugin-lab
Copy-Item -Recurse examples/plugins/seo,examples/plugins/reading-time -Destination $lab.FullName
$env:PLUGINS_DIR = $lab.FullName
$env:PLUGIN_PYTHON = (Get-Command python).Source
$env:MDHAPS_API_URL = 'http://127.0.0.1:8020/api'
$env:NODE_ENV = 'development'
node core/plugin-host/dist/index.js
```

4. في طرفية أخرى افحص `GET http://127.0.0.1:8030/health`. بصفتك مسؤولًا افتح الإضافات واختر المزامنة مع الخادم ثم فعّل `seo` و`reading-time`. أعد تحميل لوحة الإدارة لتحديث الإمكانات. أعد تشغيل الخدمة والمزامنة كلما تغيرت ملفات الإضافات.

## فحص النتيجة

- احفظ مسودة بعنوان وفقرة في `body`. اترك `meta_title` و`meta_description` فارغين. تملأ إضافة SEO الحقول الفارغة وتحافظ على النص المدخل يدويًا. بعد إعداد `siteUrl` اطلب `GET /api/ext/seo/sitemap.xml` عبر API لنظام إدارة المحتوى. تحقق من عدم ظهور أي عنوان لمسودة.
- يكتب مثال Python القيمة `meta.reading_minutes`. اضبط `maxWords` على قيمة موجبة صغيرة وحاول حفظ مقالة أطول. توقّع خطأ في التحقق وبقاء النسخة السابقة دون تغيير. أعد الحد إلى الصفر.
- تتطلب نقطة التقدير جلسة محرر. في Bash اضبط `MDHAPS_TOKEN` على رمز وصول المستخدم الذي حصلت عليه وفق [دليل API](api.md). بالسرعة الافتراضية تُظهر النتيجة ثلاث كلمات ودقيقة واحدة.

```bash
curl -fsS http://127.0.0.1:8020/api/ext/reading-time/estimate \
  -H "Authorization: Bearer $MDHAPS_TOKEN" \
  -H "Content-Type: application/json" -d '{"text":"One two three"}'
```

## فهرس الأمثلة

يحتوي المجلد `examples/plugins` على الأمثلة المراجَعة الواردة في الجدول أدناه. في كل مجلد ملف `README.md` يشرح خطوات التثبيت والإعدادات والقيود. انسخ المجلدات المطلوبة إلى `PLUGINS_DIR`، ثم أعد تشغيل الخدمة ونفّذ المزامنة وفعّل الإضافات كما ورد أعلاه. تظهر الأزرار في المحررات ومكتبة الوسائط بعد إعادة تحميل لوحة الإدارة وتتطلب صلاحيات المحرر. تعمل أمثلة Python بالمفسّر المحدد في `PLUGIN_PYTHON`.

| الإضافة             | بيئة التشغيل | مكان العمل                                       | الوظيفة                                                                                                                                |
| ------------------- | ------------ | ------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------- |
| `ai-assistant`      | JavaScript   | محرر المحتوى، محرر الترجمة، مكتبة الوسائط        | تقترح ترجمات وإعادة صياغة ونصوص SEO و Open Graph وأوصافًا للصور عبر Ollama أو واجهة API متوافقة مع OpenAI. يراجع شخصٌ النتيجة ويحفظها. |
| `atom`              | JavaScript   | `GET /api/ext/atom/feed.xml`                     | تقدّم خلاصة Atom 1.0 بآخر 20 مقالة منشورة.                                                                                             |
| `brand-dictionary`  | JavaScript   | محرر المحتوى                                     | تتحقق من النص وفق مصطلحات العلامة التجارية المفضلة دون تغيير المسودة.                                                                  |
| `image-palette`     | JavaScript   | مكتبة الوسائط                                    | تجد اللونين الأكثر تكرارًا في الصورة وتنسخهما كرموز HEX.                                                                               |
| `indexnow`          | JavaScript   | بعد النشر والتحديث وإلغاء النشر                  | تبلّغ محركات البحث عبر IndexNow بعنوان المقالة التي تغيّرت.                                                                            |
| `json-feed`         | JavaScript   | `GET /api/ext/json-feed/feed.json`               | تقدّم خلاصة JSON Feed 1.1 بآخر 20 مقالة منشورة.                                                                                        |
| `json-ld`           | JavaScript   | `GET /api/ext/json-ld/post/:slug`                | تقدّم ترميز schema.org Article بصيغة JSON-LD لمقالة منشورة واحدة: العنوان والتواريخ والمؤلف والصورة.                                   |
| `markdown-export`   | Python       | محرر المحتوى                                     | تنزّل المقالة الحالية بصيغة Markdown دون حفظ التغييرات.                                                                                |
| `photo-redaction`   | JavaScript   | مكتبة الوسائط                                    | تغطي المناطق المحددة بمستطيلات سوداء معتمة على نسخة PNG جديدة.                                                                         |
| `photo-studio`      | JavaScript   | مكتبة الوسائط                                    | تنشئ غلافًا بنسبة 16:9 وصورة مصغرة مربعة ونسخة WebP في مكتبة الوسائط.                                                                  |
| `reading-time`      | Python       | عند الحفظ، `POST /api/ext/reading-time/estimate` | تكتب `meta.reading_minutes` للمقالات ويمكنها فرض حد لعدد الكلمات.                                                                      |
| `rss`               | JavaScript   | `GET /api/ext/rss/feed.xml`                      | تقدّم خلاصة RSS 2.0 بآخر 20 مقالة منشورة.                                                                                              |
| `seo`               | JavaScript   | عند الحفظ، `GET /api/ext/seo/sitemap.xml`        | تملأ الحقلين الفارغين `meta_title` و `meta_description` في المقالات وتقدّم خريطة الموقع.                                               |
| `text-stats`        | JavaScript   | محرر المحتوى                                     | تحسب الكلمات أو الأحرف في كل حقل نصي دون تغيير المسودة.                                                                                |
| `translation-check` | Python       | محرر الترجمة                                     | تجد الأرقام والمتغيرات الناقصة في كل حقل مترجم.                                                                                        |
| `typographer`       | Python       | محرر المحتوى                                     | تعرض معاينة لعلامات الاقتباس والشرطات الروسية دون تعديل النص الأصلي.                                                                   |
| `utm-builder`       | JavaScript   | محرر المحتوى                                     | تنشئ روابط الحملات بوسوم UTM دون تغيير المسودة.                                                                                        |
| `watermark`         | JavaScript   | مكتبة الوسائط                                    | تحفظ نسخة WebP موقّعة في مكتبة الوسائط وتُبقي الأصل دون تغيير.                                                                         |

## كتابة إضافة

للبدء بـ JavaScript شغّل المولّد التفاعلي. ينشئ مجلدًا جديدًا في مجلد العمل الحالي. انسخ المجلد بعد مراجعته إلى `PLUGINS_DIR`. راجع `packages/plugin-api` للأنواع و`examples/plugins/seo` للاطلاع على تنفيذ عملي.

```bash
pnpm --filter create-cms-plugin build
node packages/create-cms-plugin/dist/index.js
```

بالنسبة إلى Python أنشئ مجلدًا باسم `title-check` يضم هذين الملفين. يجب أن يطابق اسم المجلد `slug`. اختر مفسّرًا ثُبّتت فيه تبعيات الإضافة مسبقًا.

`plugin.json`

```json
{
  "name": "Title check",
  "slug": "title-check",
  "version": "1.0.0",
  "runtime": "python",
  "main": "index.py"
}
```

`index.py`

```python
def check(draft, ctx):
    title = draft["fields"].get("title") or ""
    if draft["contentType"] == "post" and len(title.strip()) < 3:
        ctx.reject("A longer title is required.")

hooks = {"content.beforeSave": check}
```

جرّب عنوانًا من حرفين وآخر أطول. ينبغي أن تفشل محاولة الحفظ الأولى بالرمز `422`. يمكن لخطاف ما قبل الحفظ إرجاع قيم بديلة لـ `fields` و`meta`. حافظ على القيم غير المعنية عند إرجاع بديل. تتحكم API في `slug` و`status`. اختصر زمن تنفيذ الخطاف لأنه يعمل ضمن معاملة الحفظ. استخدم [خطافات الويب](api.md) للتكاملات المستقلة بعد تثبيت المعاملة.

## تحزيم إصدار واعتماده

1. راجع المصدر قبل التحزيم لأن التحقق ينفّذ الوحدة. تستخدم الأداة `examples/plugins` افتراضيًا. حدّد مجلدًا أب آخر عبر `--source`. أدرج البرامج النصية والبيانات الإضافية صراحةً في `releaseFiles`. احتفظ ببيانات الاعتماد خارج الأرشيف.

```bash
python core/plugin-host/package_plugin.py plugin-reading-time-v1.0.0
python core/plugin-host/test_package.py
```

2. لإصدارات GitHub الموقّعة تحقّق من مجموع التحقق والجهة المصدرة وهوية سير العمل قبل الاستخراج. أدخل المستودع والإصدار الموثوقين. نفّذ الأوامر في مجلد الملفات الثلاثة المنزّلة.

```bash
repo=spbmolot/MDHAPS-CMS
tag=plugin-reading-time-v1.0.0
sha256sum -c "$tag.zip.sha256"
cosign verify-blob --bundle "$tag.zip.bundle" \
  --certificate-identity "https://github.com/$repo/.github/workflows/plugin-release.yml@refs/tags/$tag" \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com "$tag.zip"
```

3. أوقف الخدمة وانسخ المجلد المتحقق منه. عند ضبط `NODE_ENV=production` أدرج أرقام الإصدارات المعتمدة بدقة في `PLUGINS_DIR/approved.json`. اقتصر على الإضافات المراجعة. تعطّل المصفوفة الفارغة جميع الإضافات. تتحقق القائمة من الهوية والإصدار، لذا احصر صلاحية الكتابة في حساب النشر.

```json
[{ "slug": "reading-time", "version": "1.0.0" }]
```

4. أعد التشغيل وزامن وفعّل الإضافة واختبر مسودة قبل النشر. إذا تعذر تنفيذ فحص إلزامي مضبوط، فقد يعيد الحفظ `503`. افحص سجل الخدمة والإصدار المعتمد والسر المشترك والمفسّر. للتراجع استعد مجلد الإضافات السابق واعتماداته معًا ثم أعد التشغيل والمزامنة.

## توافق القوالب والإضافات

قبل النشر أرسل ملف التعريف كاملاً إلى `POST /api/themes/check-compatibility` أو `POST /api/plugins/check-compatibility`. يعرض الرد الإصدارات والميزات المتاحة. إذا ظهر `409 extension_incompatible` فصحّح المتطلبات أو اختر إصداراً متوافقاً. فيما يلي مثالان لمتطلبات قالب وإضافة.

```json
{
  "requires": {
    "cms": ">=1.8.0 <2.0.0",
    "api": ">=1.8.0 <2.0.0",
    "sdk": ">=1.0.0 <2.0.0",
    "capabilities": ["content", "i18n", "forms", "previewRoutes"]
  }
}
```

```json
{
  "requires": {
    "cms": ">=1.8.0 <2.0.0",
    "api": ">=1.8.0 <2.0.0",
    "pluginApi": ">=1.2.0 <2.0.0",
    "capabilities": ["hooks", "python"]
  }
}
```

استخدم إصدارات مستقرة بالصيغة `x.y.z`. المعاملات المتاحة هي `=` و`>` و`>=` و`<` و`<=` و`^` و`~`. يجب استيفاء كل الشروط المفصولة بمسافات. صرّح بالميزات اللازمة فقط من قائمة النوع المعني.

```text
theme   content i18n pageBlocks forms previewRoutes menus
plugin  hooks routes adminActions contentTypes fields python settings
```

ما زال النظام يقبل ملفات التعريف القديمة دون `requires` والمفتاحين `mdhapsVersion` و`requires.mdhaps`. انقل القيد عند الترقية إلى `requires.cms` وأضف النطاقات المختبرة وارفع إصدار الإضافة وحدّث `approved.json`. اختبر المزامنة وحفظ المسودة في موقع الاختبار قبل النشر.

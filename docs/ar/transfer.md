# الاستيراد وبيئة الاختبار المعزولة

## تجهيز ملف التصدير

خذ نسخة احتياطية من الموقع وشغّل `init_db.py` لتطبيق الترحيل `028`. افتح `/transfer` بصلاحية `content:write`. استخدم ترميز UTF-8. الحد الإجمالي لكل عملية رفع هو 8 MiB، و1,000 سجل مصدر بما فيها السجلات المتخطاة، و120,000 حرف لكل حقل. قسّم الملفات الكبيرة حسب التاريخ أو صفحة استجابة API. تتيح الواجهة القديمة دون `migration: true` حتى 2 MiB و200 سجل.

صدّر فقط ما يحق لك مشاركته واحذف الأسرار والبيانات الشخصية قبل الرفع. يتعرف المعالج على التنسيق من البنية ويتخطى السجلات التي يتبين أنها خاصة أو محمية بكلمة مرور أو مخصصة للنظام. تجنب خلط التنسيقات واستخدام DTD وتعريفات الكيانات في XML. تجد الأمثلة الجديدة في `examples/migration/`.

| المصدر | البيانات المطلوب حفظها | مثال |
| --- | --- | --- |
| [WordPress WXR](https://wordpress.org/documentation/article/tools-export-screen/) | من «أدوات ← تصدير» اختر المقالات أو الصفحات بتنسيق XML. | `examples/studio/wordpress-demo.xml` |
| WordPress REST [posts](https://developer.wordpress.org/rest-api/reference/posts/) / [pages](https://developer.wordpress.org/rest-api/reference/pages/) | احفظ استجابة JSON مع `type` و`link` و`title.rendered` و`content.rendered`. | `wordpress-rest.json` |
| [Ghost](https://ghost.org/help/exports/) · [JSON](https://docs.ghost.org/migration/custom) | استخدم `data.posts` أو `db[0].data.posts`. الأولوية لمحتوى HTML. تحقق من عدم ضياع بطاقات عند تبسيط Lexical وMobiledoc والنصوص. | `ghost.json` |
| [Drupal JSON:API](https://www.drupal.org/docs/core-modules-and-themes/core-modules/jsonapi-module/fetching-resources-get) | احفظ `data` من `node--article` أو `node--page` مع `attributes.body` و`path.alias`. يفضل النص المعالج. | `drupal.json` |
| [Joomla Web Services](https://manual.joomla.org/docs/next/web-services-api/) | استخدم `data` من `/api/index.php/v1/content/articles` مع `attributes.text` أو مع `introtext` و`fulltext` معًا. اقتصر على المقالات العامة. | `joomla.json` |
| [JSON Feed](https://www.jsonfeed.org/version/1.1/) / [RSS 2.0](https://www.rssboard.org/rss-specification) / [Atom](https://www.rfc-editor.org/rfc/rfc4287.html) | استخدم `items` مع `content_html` أو `content_text`، أو `item` مع `content:encoded` في RSS، أو `entry` مع `content` في Atom. راجع العناوين المستنتجة والملخصات المستخدمة عند غياب النص الكامل. | `jsonfeed.json` / `rss.xml` / `atom.xml` |
| CSV / JSON | أدرج `title` مع `body` أو `content`. استخدم ملف CSV بصف عناوين أو مصفوفة JSON أو كائنًا يحتوي على `items`. أضف العنوان القديم `url` إن توفر. | ↓ |

```csv
type,slug,title,body,excerpt
post,summer,Summer,"<p>Our garden is open.</p>",News
page,services,Services,What we do,
```

```json
[{ "type": "page", "slug": "team", "fields": { "title": "Team", "body": "About us" } }]
```

## تصدير WordPress من سطر الأوامر اختياريًا

من `core/api` استبدل عنوان المثال بعنوان الجذر العام للموقع. يقتصر الدعم على المقالات والصفحات العامة غير المحمية بكلمة مرور عبر HTTPS على المنفذ 443. لا يدعم تسجيل الدخول أو الخوادم الوسيطة أو إعادة التوجيه.

```sh
python -m scripts.export_wordpress https://example.org/blog --output ./wp-export --media
```

بعد الانقطاع كرر الأمر نفسه مع `--resume`. استخدم مجلدًا جديدًا عند تغيير المرشحات أو البيانات. اختر الأنواع عبر `--types posts pages` أو فترة بتوقيت UTC مثل `--after 2024-01-01 --before 2025-01-01` أو حدًا مثل `--limit 500`. راجع `--help`. لاستيراد المحتوى، اختر ملفًا واحدًا أو عدة ملفات `part-*.json` من عملية التصدير نفسها. يدمج المعالج الملفات حسب ترتيب أرقامها. يجب ألا يتجاوز مجموع الملفات المختارة 8 MiB و1,000 سجل.

مع `--media` يمكن للأداة حفظ صور JPEG وPNG وWebP وGIF من `wp-content/uploads` في الموقع نفسه حسب `img src` و`featured_media`. الحد لكل ملف 8 MiB و25 ميغابكسل. اضبط `--media-limit` بين 1 و1,000 عنوان. احتفظ بـ `media-map.json` و`media/` معًا.

## المراجعة والاستيراد

1. راجع HTML المنقّى والتحذيرات والحقول المطلوبة. تأكد من أن العنوان والمتن غير فارغين. تُحذف البرامج النصية والوسوم غير المدعومة والروابط غير الآمنة.
2. راجع نقل الأحرف السيريلية إلى اللاتينية والعناوين المحجوزة. اختر اسمًا متاحًا عند التعارض. لا يستبدل المعالج المحتوى الموجود.
3. يُتخطى المحتوى المستورد سابقًا حتى بعد تغيير اسمه. في صادرات WordPress عبر WXR وCLI يُستخدم عنوان الموقع ومعرّف السجل معًا عند توفرهما. في الحالات الأخرى تعتمد المطابقة على العنوان المطلق القديم أو بصمة المحتوى عند غيابه. قارن الإصدارات الموسومة بـ `changed` يدويًا.
4. لنسخ الصور المطابقة اختر مجلد التصدير بأكمله بشكل منفصل وأكد الرفع بصلاحية `media:write:own`. لا يجلب الخادم الملفات من عناوين خارجية. تبقى الملفات المرفوعة في مكتبة الوسائط المشتركة عند إلغاء الاستيراد.
5. استورد المسودات المختارة على دفعات من 50. أعد المعاينة إذا تغيرت الوجهة. في Default تُحوّل روابط المحتوى المختار والمستورد سابقًا حسب العنوان إلى `/blog/slug` للمقالات و`/slug` للصفحات. افحص الروابط الأخرى يدويًا.
6. نزّل تقرير العناوين بتنسيق CSV أو JSON. راجع المسودات وانشرها بشكل مستقل قبل إعداد إعادة التوجيه. تحقق من القوالب المخصصة وStudio على حدة. تتطلب صفحات Studio حقل `blocks` ولا توجد مدونة فيه.

خطط بشكل مستقل لنقل الملفات والمستخدمين والقوالب والتعليقات والترجمات والإعدادات. لا تُنقل هذه العناصر تلقائيًا.

## تجربة تعديلات محددة

في `/sandbox` احصر الاختيار في 1–1,000 سجل. أنشئ نسخة وعدّل الحقول أو الكتل وقارن المسارات المتغيرة وعاين النتيجة. قد تعكس خدمات Studio المتصلة بيانات الموقع الفعلي. تشمل النسخة المحتوى المحدد ولا تصلح نسخة احتياطية كاملة للخادم.

اعتمد التغييرات وراجع عناوين الوجهة وطبّق العناصر المحددة فقط بصلاحية `content:publish`. تتحدّث السجلات المنشورة على الموقع وتظل المسودات كما هي. عالج التعارضات مع النسخة الحالية قبل المحاولة مجددًا. لا يُلغي حذف بيئة الاختبار التعديلات المطبّقة. استخدم [سجل النسخ](content.md) للتراجع.

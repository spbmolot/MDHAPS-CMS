# إصدارات المصدر والدليل

## اختيار الملفات

نزّل جميع الملفات من إصدار واحد على [صفحة إصدارات MDHAPS](https://github.com/spbmolot/MDHAPS-CMS/releases). أسماء الملفات أدناه تخص الإصدار `1.3.1`.

| الملف                          | الغرض                                                                           |
| ------------------------------ | ------------------------------------------------------------------------------- |
| `mdhaps-1.3.1.tar.gz`          | مصادر Linux مع المثبّتات وأمثلة الإعدادات                                       |
| `mdhaps-1.3.1.zip`             | الملفات نفسها بصيغة ZIP لنظام Windows                                           |
| `manifest.json`                | مراجعة Git وإصدارات الأدوات والمسارات والأحجام والصلاحيات وبصمة SHA-256 لكل ملف |
| `SHA256SUMS`                   | مجاميع التحقق لأرشيفي المصدر وملف التعريف                                       |
| `mdhaps-1.3.1-docs.zip`        | دليل بعشر لغات للقراءة دون اتصال                                                |
| `mdhaps-1.3.1-docs.zip.sha256` | مجموع التحقق للدليل                                                             |

استخدم المرفقات التي تحمل اسم المشروع. قد تختلف أرشيفات Source code التي يولّدها GitHub تلقائيًا في المحتوى ومجاميع التحقق. ينزّل التثبيت التبعيات عبر الشبكة. لقراءة الدليل دون اتصال استخرج أرشيف الدليل كاملًا وافتح `index.html` في المجلد الناتج.

## التحقق من التنزيل

نزّل أرشيف منصتك و`SHA256SUMS` في مجلد واحد. تأكد من المستودع والوسم ومصدر مجموع التحقق قبل تشغيل المثبّت. يكشف مجموع التحقق التلف لكنه لا يثبت بمفرده هوية الناشر. توقف عند أي اختلاف ونزّل الملفات المتطابقة مجددًا من الإصدار نفسه.

على Linux نفّذ الأوامر التالية في مجلد التنزيل. لفحص الملفات الثلاثة معًا نزّل الأرشيفين وملف التعريف وشغّل `sha256sum --check SHA256SUMS`.

```bash
grep -F '  mdhaps-1.3.1.tar.gz' SHA256SUMS | sha256sum --check --strict &&
  tar -xzf mdhaps-1.3.1.tar.gz
```

على Windows استخدم PowerShell. اختر مسار استخراج غير مستخدم.

```powershell
$archive = "mdhaps-1.3.1.zip"
$expected = (Get-Content SHA256SUMS | Where-Object { $_.EndsWith("  $archive") })
if (@($expected).Count -ne 1) { throw "Missing or duplicate checksum" }
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $archive).Hash -ne $expected.Split(" ")[0]) {
    throw "SHA-256 mismatch"
}
Expand-Archive -LiteralPath $archive -DestinationPath .\mdhaps-download
```

بعد التحقق افتح `mdhaps-1.3.1` واتبع [دليل التثبيت](installation.md). احتفظ بملف التعريف والأرشيف لاستعادة الإصدار نفسه عند التراجع.

## البناء المحلي للقائمين على الصيانة

استخدم نسخة نظيفة مستنسخة من فرع الإصدار. تحقّق من الإصدارات في `.node-version` و`package.json` وفعّل بيئة Python 3.12 وثبّت التبعيات. إذا لم يوفر Linux سوى `python3` فاستخدمه بدلًا من `python`.

```sh
git status --short
pnpm install --frozen-lockfile
python -m pip install -r core/api/requirements-dev.txt
python tools/reference.py --check
python tools/credits/generate.py --check
pnpm docs:check
pnpm test:release
pnpm lint
pnpm type-check
pnpm test
pnpm build
```

يجب أن تتطابق نسخة الموقع في `package.json` ونسخة المشروع في `core/api/pyproject.toml` وقيمة `__version__` في `core/api/app/__init__.py`. ثبّت التغييرات في Git قبل التحزيم. يقرأ برنامج البناء `HEAD` مع نهايات الأسطر الأصلية في Git لإتاحة إعادة إنتاج حزم المصدر. لا تشمل أرشيفات المصدر التعديلات المحلية أو التغييرات المجهزة للتثبيت أو الملفات غير المتتبّعة. يقرأ مولّد HTML شجرة العمل.

```sh
pnpm release:build
pnpm release:verify
pnpm docs:build
python tools/release/manual.py
```

تجد المصادر في `dist/release` والدليل المحلي في `dist/manual`. استخدم مجلدات إخراج فارغة لبناء جديد. يمكنك اختيار مجلد آخر لمخرجات المصدر. يتحقق المثال أيضًا من تطابق الوسم المطلوب مع رقم الإصدار.

```sh
python tools/release/source.py build --tag v1.3.1 --output dist/candidate
python tools/release/source.py verify --tag v1.3.1 --output dist/candidate
```

يقارن برنامج البناء المسارات وأنواع الملفات وأوضاعها ومحتويات الأرشيفين بما في Git. يرفض الروابط وتعارضات حالة الأحرف وملفات البيئة المحلية وبيانات التشغيل الشائعة في مجلدات المصدر. راجع التغييرات يدويًا قبل الدفع. لا يستطيع مرشح المسارات اكتشاف سر مضمّن في الشفرة. راجع أيضًا [الترخيص ونسب الأعمال](licensing.md).

## الفحوص والمسودات على GitHub

1. يختبر [التكامل المستمر](../../.github/workflows/ci.yml) التحديث على SQLite ويختبر [فحص التراجع](../../.github/workflows/profile.yml) التحديث على PostgreSQL مع الوصول إلى الموقع عبر nginx. يبدأ الاختباران بشفرة الإصدار `v1.0.0`، ثم يحدّثان المخطط من `026` إلى `028` ويتحققان من إمكانية استعادة الإصدار السابق وبياناته. لتكرار اختبار SQLite محليًا، شغّل `python deploy/installers/recovery_drill.py --require-node-build` في نسخة مستنسخة من مستودع Git تحتوي على وسم الإصدار.
2. اختبر النسخة المرشحة بتشغيل [توزيع المصدر](../../.github/workflows/distribution.yml) يدويًا في Actions. يبني Linux وWindows الأرشيفين ويتحققان منهما ويستخرجان الصيغة الأصلية لكل نظام ويفحصان متطلبات المثبّت ويثبّتان التبعيات من ملف القفل.
3. ابحث عن `mdhaps-source-Linux` و`mdhaps-source-Windows` و`mdhaps-offline-manual` في نتائج CI. مدة الاحتفاظ بالمخرجات 14 يومًا. ينتهي التشغيل اليدوي دون إنشاء إصدار.
4. بعد اتخاذ قرار الإصدار فقط ادفع وسمًا جديدًا مثل `v1.3.1` للتغيير المتحقق منه. احمِ وسوم `v*` بقواعد المستودع. يعيد إنشاء الوسم تشغيل CI واختبار الترقية والتراجع. عند النجاح تفحص مهمة مستقلة بصلاحية `contents: write` ملفات التعريف ومجاميع التحقق والتغيير الموسوم. ترفق ملفات بناء واحد للمصدر وبناء الدليل المنفصل بـ[مسودة غير منشورة](https://cli.github.com/manual/gh_release_create).
5. افتح المسودة وراجع المرفقات وأضف إرشادات الترحيل والتراجع إلى ملاحظات الإصدار. إذا انقطع الرفع فافحص أي مسودة جزئية أولًا. ينشر الإصدار أحد القائمين على الصيانة. [نشر الحزم على npm](../../.github/workflows/release.yml) و[تحديث الخوادم](../../.github/workflows/deploy.yml) عمليتان مستقلتان.

يشمل الاختباران أيضًا الانتقال من `1.2.0` إلى `1.3.0` ثم التحديث من `1.3.0` إلى الشفرة الحالية دون تغيير المخطط. نفّذ الأمر أدناه لتجربة التحديث الأخير والتراجع عنه محليًا. قارن المحتوى والملفات والروابط مع مصادر الاستيراد.

```sh
python deploy/installers/recovery_drill.py --from-ref v1.3.0 --require-node-build
```

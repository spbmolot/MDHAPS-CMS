# النسخ الاحتياطي والاستعادة والتراجع

تتضمن نسخة الموقع الاحتياطية قاعدة البيانات والمرفوعات بما فيها نسخ WebP والإعدادات والإضافات المحلية مع `approved.json` ونسخة من `core/api/.env` باسم `api.env` عند توفره. حافظ على سريتها. احتفظ بشكل منفصل بإصدار المصدر أو معرّف تغيير Git الدقيق وإعدادات الخدمات والشهادات وأي أسرار تُمرّر خارج الملف. خطّط لاستعادة مستقلة لـ Redis وClickHouse والتخزين الخارجي. يُعاد بناء فهرس البحث من المحتوى.

## إنشاء أرشيف والتحقق منه

نفّذ الأوامر بصفتك مشغّل النسخ الاحتياطي. تستخدم الأوامر المواقع الافتراضية لمثبّتات الخدمات. لنسخة تطوير نفّذها من `core/api` بمفسّر `.venv` الموجود في الجذر. للحصول على لقطة متسقة للترحيل أوقف الكتابة مؤقتًا بما فيها عمليات API والمهام الخلفية ومضيف الإضافات. قد يلتقط النسخ المجدول لموقع يعمل الملفات وصفوف قاعدة البيانات في أوقات مختلفة قليلًا.

استبدل مسار الأرشيف في المثال بالاسم الدقيق الوارد في سجل الإنشاء. يقرأ `verify` الأرشيف دون استبدال بيانات الموقع. يتطلب `--match-release` تطابق ملفات API والترحيل. استخدم `--expected-revision` عند الحاجة مع رقم المراجعة المسجّل لهذا الأرشيف تحديدًا.

```bash
cd /var/www/mdhaps/core/api
sudo venv/bin/python scripts/backup.py create --label manual --keep 14
sudo venv/bin/python scripts/backup.py list
ARCHIVE=/var/www/mdhaps/backups/mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz
sudo venv/bin/python scripts/backup.py verify "$ARCHIVE" --match-release
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
$py = '.\venv\Scripts\python.exe'
& $py scripts\backup.py create --label manual --keep 14
if ($LASTEXITCODE) { throw 'Backup failed' }
& $py scripts\backup.py list
$archive = 'C:\Sites\mdhaps\backups\mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz'
& $py scripts\backup.py verify $archive --match-release
if ($LASTEXITCODE) { throw 'Verification failed' }
```

- يُطبَّق `--keep` على كل تسمية على حدة. تحتفظ المهمة الليلية بـ 14 أرشيفًا بلا تسمية وتحتفظ التحديثات بـ 10 نسخ `before-update`. يعطّل `--keep 0` حذف النسخ القديمة لهذا الأمر. راقب المساحة التي تشغلها نسخ `pre-restore` ولقطات الإصدارات.
- افحص `mdhaps-backup.timer` على Linux ومهمة `MDHAPS backup` المجدولة على Windows. راجع آخر تنفيذ والمساحة المتاحة على القرص. وجود جدول وحده لا يثبت نجاح النسخ الاحتياطي.
- إذا خصصت موقعًا للإضافات فحدّد `--plugins-dir` قبل الأمر الفرعي واستخدمه بالطريقة نفسها في الجدول وأوامر الإنشاء والاستعادة. يبقي التنسيق القديم 1 ملفات الإضافات المحلية دون تغيير. احتفظ بنسخة مستقلة منها.

## التخزين الخارجي

1. اربط وحدة تخزين منفصلة لهذا الموقع. تأكد من قدرة خدمة النسخ الاحتياطي على الوصول إلى الوحدة المطلوبة. عندئذ فقط أنشئ ملف العلامة الفارغ `.mdhaps-offsite` في المجلد المرتبط. تساعد العلامة على اكتشاف غياب الربط.
2. جهّز مجلدًا للمفتاح الخاص خارج التثبيت ومجلدات البيانات وموقعي النسخ الاحتياطي. شغّل `keygen` مرة واحدة. احتفظ بنسخة محمية مستقلة للمفتاح ولا تتخلّ عن المفاتيح القديمة ما دمت بحاجة إلى الأرشيفات المقابلة.
3. أضف المسارين المطلقين إلى `core/api/.env`. على Windows اختر مسارًا تستطيع المهمة المجدولة الوصول إليه، بما فيه مسار UNC عند الحاجة. يبقى النسخ محليًا إذا تُرك الإعدادان فارغين. يفشل النسخ عند غياب المفتاح أو نقص الإعدادات أو غياب العلامة.

```bash
cd /var/www/mdhaps/core/api
sudo touch /mnt/remote/mdhaps-site/.mdhaps-offsite
sudo venv/bin/python scripts/backup.py keygen /etc/mdhaps/keys/site.key
```

```dotenv
MDHAPS_OFFSITE_DIR=/mnt/remote/mdhaps-site
MDHAPS_BACKUP_KEY_FILE=/etc/mdhaps/keys/site.key
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
New-Item -ItemType File -Path 'X:\mdhaps-site\.mdhaps-offsite'
.\venv\Scripts\python.exe scripts\backup.py keygen C:\Ops\keys\site.key
```

```dotenv
MDHAPS_OFFSITE_DIR=X:/mdhaps-site
MDHAPS_BACKUP_KEY_FILE=C:/Ops/keys/site.key
```

كرّر الإنشاء. تأكد من وجود الملف المشفّر `.tar.gz.enc` في التخزين الخارجي وافحص `config/.last-offsite-backup.json`. يظل الملف المحلي `.tar.gz` حساسًا. اختبر الاستعادة من النسخة الخارجية بالمفتاح المحفوظ منفصلًا. وجود نقطة ربط محلية وحده لا يؤكد احتفاظ جهاز آخر بنسخة.

## الاستعادة إلى وجهة منفصلة

1. استخدم شفرة مصدرية موثوقة تطابق الأرشيف وبيئة Python مجهزة ومجلدات بيانات فارغة ومحرك قاعدة البيانات نفسه. حافظ على الموقع والقاعدة الأصليين دون تغيير. لـ PostgreSQL جهّز قاعدة منفصلة فارغة مع توفر `pg_dump` و`pg_restore` و`psql`. لا تشغّل `init_db.py` قبل الاستعادة. وفّر مساحة مؤقتة لاستخراج الأرشيف ونسخ مجلدات البيانات.
2. أبقِ وجهة الاستعادة معزولة عن الشبكة. أوقف API ومضيف الإضافات وعطّل الكتابة المجدولة والإشعارات الصادرة والتكاملات. هيّئ مثيلي Redis وبحث منفصلين للاختبار. لا تربط تثبيت الاختبار مطلقًا بقاعدة بيانات فعلية.
3. تحقق من الأرشيف في الوجهة. للأرشيفات المشفّرة قدّم المفتاح المطابق عبر `MDHAPS_BACKUP_KEY_FILE`. إذا احتجت الإعدادات المؤرشفة، فاستخدم `verify --extract-env` مع ملف خاص جديد خارج الموقع. راجع بيانات الاعتماد والمسارات والروابط وكيّفها قبل كتابة `core/api/.env` في الوجهة. يحافظ أمر الاستعادة على هذا الملف.
4. تستبدل الأوامر التالية قاعدة بيانات الوجهة ومجلدات البيانات المُدارة. تحقّق أولًا من المسارات والأرشيف. أبقِ نسخة الأمان التلقائية مفعّلة. إذا اختلف مخطط PostgreSQL عن المراجعة المؤرشفة، فاستعد إلى قاعدة فارغة. إذا كان الأرشيف من إصدار آخر فجهّز أولًا مصدرًا مطابقًا.

```bash
cd /srv/recovered/core/api
ARCHIVE=/mnt/remote/mdhaps-site/mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz.enc
export MDHAPS_BACKUP_KEY_FILE=/etc/mdhaps/keys/site.key
venv/bin/python scripts/backup.py verify "$ARCHIVE" --match-release && \
  venv/bin/python scripts/backup.py restore "$ARCHIVE" --match-release --yes
```

```powershell
Set-Location C:\Recovered\core\api
$py = '.\venv\Scripts\python.exe'
$archive = 'X:\mdhaps-site\mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz.enc'
$env:MDHAPS_BACKUP_KEY_FILE = 'C:\Ops\keys\site.key'
& $py scripts\backup.py verify $archive --match-release
if ($LASTEXITCODE) { throw 'Verification failed' }
& $py scripts\backup.py restore $archive --match-release --yes
if ($LASTEXITCODE) { throw 'Restore failed' }
```

## التراجع عن تحديث فاشل

أبقِ الزيارات معلّقة. أوقف جميع عمليات الكتابة وانتظر انتهاء مهام النسخ الاحتياطي. على الخادم المعني استخدم أرشيف `before-update` المتحقق منه ولقطة المصدر السابقة المحددين في سجل التحديث. تفترض الأمثلة التالية تثبيتًا من مصدر محلي وأرشيفًا معيّنًا تمت مراجعته وإعدادات وجهة صحيحة ونسخة احتياطية إضافية متحققًا منها. لـ PostgreSQL اختر قاعدة منفصلة فارغة قبل الاستعادة بين إصدارات مختلفة للمخطط. قد تختلف الشفرة الحالية عن الإصدار السابق، لذا تحقّق بصورة منفصلة باستخدام شفرة مطابقة قبل الاستعادة في الموقع نفسه.

```bash
set -e
cd /var/www/mdhaps/core/api
sudo systemctl stop mdhaps-admin mdhaps-theme mdhaps-api mdhaps-plugins
name=mdhaps-YYYYMMDD-HHMMSS-fff-before-update
archive="/var/www/mdhaps/backups/$name.tar.gz"
source_dir="/var/www/mdhaps/backups/source-$name"
sudo test -f "$source_dir/package.json"
sudo venv/bin/python scripts/backup.py verify "$archive"
sudo venv/bin/python scripts/backup.py restore "$archive" --yes
sudo MDHAPS_SOURCE_DIR="$source_dir" bash /var/www/mdhaps/deploy/installers/update.sh --no-backup
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
Stop-Service -Name mdhaps-admin,mdhaps-theme,mdhaps-api,mdhaps-plugins -ErrorAction Stop
$name = 'mdhaps-YYYYMMDD-HHMMSS-fff-before-update'
$archive = "C:\Sites\mdhaps\backups\$name.tar.gz"
$env:MDHAPS_SOURCE_DIR = "C:\Sites\mdhaps\backups\source-$name"
if (!(Test-Path "$env:MDHAPS_SOURCE_DIR\package.json")) { throw 'Release missing' }
$py = '.\venv\Scripts\python.exe'
& $py scripts\backup.py verify $archive
if ($LASTEXITCODE) { throw 'Verification failed' }
& $py scripts\backup.py restore $archive --yes
if ($LASTEXITCODE) { throw 'Restore failed' }
& 'C:\Sites\mdhaps\deploy\installers\update.ps1' -NoBackup
```

يستخدم تثبيت Git تغييرًا سابقًا بدلًا من مجلد إصدار. لا تنفّذ عندئذ فحوص مجلد المصدر أعلاه. بعد استعادة البيانات المطابقة ألغِ ضبط `MDHAPS_SOURCE_DIR` وشغّل أداة التحديث المثبّتة مع `--ref COMMIT --no-backup` أو `-Ref COMMIT -NoBackup`. استبدل `COMMIT` بالمعرّف المسجّل. تتخطى هذه الخيارات نسخة أداة التحديث الاحتياطية، لذا لا تستخدمها إلا مع نسخة استعادة متحقق منها.

## تأكيد الاستعادة

تأكد من وصول الخدمة إلى مجلدات البيانات واحمِ أسرار الإعدادات. راجع [جاهزية الخادم](production.md) ودخول المسؤول والمنشورات المترجمة وروابط الوسائط واعتمادات الإضافات والبحث والنسخة الاحتياطية التالية. إذا كان البحث مفعّلًا ولم تُعِد أداة التحديث بناء الفهرس، فنفّذ `python scripts/reindex_search.py` من `core/api` ببيئة الوجهة. قارن البيانات بآخر نشر معروف. سجّل وقت اللقطة والمدة التي استغرقتها الاستعادة قبل استئناف الزيارات.

## التحقق من الملفات الأصلية

عند إنشاء النسخة الاحتياطية وفحصها واستعادتها يقارن النظام الملفات الأصلية بسجلات الوسائط في لقطة SQLite أو PostgreSQL. يتحقق من وجودها وحجمها وقيمة `SHA-256` إذا كانت مسجّلة. عند وجود اختلاف تُرفض النسخة الجديدة قبل تدوير النسخ السابقة. أوقف الكتابة مؤقتًا، وأنشئ نسخة جديدة واختبر الاستعادة في بيئة منفصلة.

عند استعادة SQLite لأول مرة يمكن أن يتضمن مجلد الإضافات الافتراضي الملف `plugins/README.md` دون تعديل وملفات `.gitkeep` فارغة. إذا وجدت بيانات أخرى فاحتفظ بها واختر مجلدات وجهة فارغة.

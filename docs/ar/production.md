# التثبيت على الخادم والتحديثات والمراقبة

**لم يُنشر الإصدار `2.0.0-rc.1` بعد. استخدم نسخة اختبار معزولة فقط. احتفظ بالشيفرة السابقة وأنشئ نسخة احتياطية للبيانات وجرّب الرجوع قبل التحديث.**

استخدم مثبّتات الخدمات على خادم معزول يستطيع فيه MDHAPS التحكم بالموقع وأسماء الخدمات والمنافذ المختارة وإعدادات الوكيل. استخدم [المثبّت المحلي](installation.md) على محطة العمل. حدّد فترة صيانة وجهّز [نسخة احتياطية مجرّبة](recovery.md) قبل تغيير تثبيت قائم.

## قبل البدء

1. جهّز Ubuntu أو Debian مع `apt-get` و`systemd` أو Windows Server بصلاحيات المسؤول. اختر نظامًا يتوفر فيه Python `3.12`. يتطلب البناء Node.js `>=24.24.0 <25` وpnpm `8.15.0`. يمكن للمثبّتات تثبيت حزم النظام، لذا راجعها قبل تشغيلها بصلاحيات المسؤول.
2. وجّه النطاق إلى هذا المضيف. اسمح بالاتصالات على المنفذين `80` و`443` وتحقق من سجلات IPv4 وIPv6. احجز المنافذ الداخلية للعمليات المحلية. إذا كان وكيل أو موازن أحمال ينهي اتصال TLS بالفعل، فعدّل إعدادات الأصل وإعادة التوجيه فيه قبل السماح بالزيارات.
3. جهّز Redis مخصصًا لجلسات المتصفح. على Linux يُثبَّت Redis محليًا. على Windows يُستخدم افتراضيًا خادم موجود على `127.0.0.1:6379` أو العنوان المحدد في `MDHAPS_REDIS_URL`. يختار الإعداد الاختياري `MDHAPS_REDIS=1` برنامج Memurai Developer للتطوير أو الاختبار فقط وفق [الأسئلة الشائعة للمورّد](https://www.memurai.com/faq).
4. اختر SQLite لموقع صغير أو جهّز قاعدة PostgreSQL فارغة ومالكًا لها وأدوات عميل متوافقة. لا ينشئ أي مثبّت خادم قاعدة PostgreSQL نيابة عنك. خطّط لمساحة التبعيات والبناء والملفات المرفوعة والاستعادات المؤقتة والنسخ الاحتياطية.
5. تحقّق من مجموع التحقق للإصدار واستخرج الشفرة إلى مجلد منفصل عن الوجهة. احتفظ بهذا الإصدار متاحًا. للمستودع الخاص استخدم نسخة عمل موثوقة ومرّر مسارها عبر `MDHAPS_SOURCE_DIR`. لا تضع رموز الوصول في رابط المستودع مطلقًا.

## Linux مع nginx وsystemd

نفّذ الأوامر من مجلد المصدر. يسأل المثبّت التفاعلي عن الوجهة والنطاق والمنافذ والخدمات وقاعدة البيانات وبيانات اعتماد المسؤول. الوجهة الافتراضية `/var/www/mdhaps`.

```bash
sudo MDHAPS_SOURCE_DIR="$PWD" bash deploy/installers/install.sh
```

للتثبيت دون تدخل المستخدم مرّر `MDHAPS_ADMIN_PASSWORD` من متغير مهمة محمي. استبدل النطاق والعنوان في المثال. يطلب الأمر التالي شهادة Let's Encrypt عبر Certbot ويفعّل البحث ويُبقي ClickHouse معطّلًا. استخدم طريقة تثبيت واحدة لكل موقع.

```bash
sudo --preserve-env=MDHAPS_ADMIN_PASSWORD \
  MDHAPS_NONINTERACTIVE=1 MDHAPS_SOURCE_DIR="$PWD" \
  MDHAPS_INSTALL_DIR=/var/www/mdhaps MDHAPS_DOMAIN=cms.example.org \
  MDHAPS_ADMIN_EMAIL=admin@example.org MDHAPS_DB=sqlite \
  MDHAPS_HTTPS=1 MDHAPS_LE_EMAIL=admin@example.org \
  MDHAPS_SEARCH=1 MDHAPS_ANALYTICS=0 bash deploy/installers/install.sh
```

نفّذ هذه الفحوص من المضيف. إذا لم يتوفر `systemd`، فقد يكتب البرنامج الملفات دون تشغيل الخدمات. اعتبر التثبيت غير مكتمل في هذه الحالة.

```bash
sudo nginx -t
sudo systemctl status mdhaps-api mdhaps-admin mdhaps-theme mdhaps-plugins --no-pager
sudo systemctl list-timers mdhaps-backup.timer
sudo journalctl -u mdhaps-api -u mdhaps-admin -u mdhaps-theme -n 60 --no-pager
```

## Windows Server مع IIS وNSSM

افتح Windows PowerShell بصلاحيات المسؤول في مجلد المصدر. يستخدم المثبّت Chocolatey وIIS URL Rewrite وARR وNSSM، واختياريًا win-acme. جهّز اتصال Redis أولًا. الوجهة الافتراضية `C:\Sites\mdhaps`.

```powershell
$env:MDHAPS_SOURCE_DIR = (Get-Location).Path
.\deploy\installers\install.ps1
```

للتثبيت دون تدخل المستخدم مرّر `MDHAPS_ADMIN_PASSWORD` و`MDHAPS_REDIS_URL` إلى عملية تجهيز معزولة. استبدل قيم المثال قبل البدء. يستخدم هذا الإعداد مثيل Redis قائمًا. لا يثبّت مثبّت Windows خدمة ClickHouse.

```powershell
$env:MDHAPS_NONINTERACTIVE = '1'
$env:MDHAPS_SOURCE_DIR = (Get-Location).Path
$env:MDHAPS_INSTALL_DIR = 'C:\Sites\mdhaps'
$env:MDHAPS_DOMAIN = 'cms.example.org'
$env:MDHAPS_ADMIN_EMAIL = 'admin@example.org'
$env:MDHAPS_DB = 'sqlite'
$env:MDHAPS_HTTPS = '1'
$env:MDHAPS_LE_EMAIL = 'admin@example.org'
$env:MDHAPS_REDIS = '0'
$env:MDHAPS_SEARCH = '1'
.\deploy\installers\install.ps1
```

افحص حالة الخدمات ومهمة النسخ الاحتياطي وسجلات المثبّت.

```powershell
Get-Service -Name mdhaps-api,mdhaps-admin,mdhaps-theme,mdhaps-plugins
Get-ScheduledTaskInfo -TaskName 'MDHAPS backup'
Get-Content -LiteralPath 'C:\Sites\mdhaps\logs\install.log' -Tail 60
```

## معلمات المثبّت

| المتغير                                                                            | المعنى                                                                                                                                                 |
| ---------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `MDHAPS_SITE_NAME`, `MDHAPS_DOMAIN`                                                | اسم الموقع واسم المضيف دون بروتوكول أو مسار.                                                                                                           |
| `MDHAPS_THEME` | لإنشاء موقع Studio جديد اضبط `MDHAPS_THEME=studio`. القيمة المبدئية هي `default`. تتطلب الأمثلة قاعدة بيانات ومجلد إعدادات فارغين. تحتفظ التحديثات بالقالب المختار. يتحقق المثبّت من القالب النشط في واجهة API ويطابق الإصدار واللغات والكتل العاملة مع ملف التعريف. |
| `MDHAPS_PORT_API`, `MDHAPS_PORT_ADMIN`, `MDHAPS_PORT_THEME`, `MDHAPS_PORT_PLUGINS` | المنافذ الداخلية. تبدأ القيم الافتراضية من `8020` و`3011` و`3010` و`8030`. استخدم منافذ متاحة ومختلفة.                                                 |
| `MDHAPS_DB`                                                                        | `sqlite` أو `postgresql`. وفي حالة PostgreSQL اضبط أيضًا `MDHAPS_DB_HOST` و`MDHAPS_DB_PORT` و`MDHAPS_DB_NAME` و`MDHAPS_DB_USER` و`MDHAPS_DB_PASSWORD`. |
| `MDHAPS_SEARCH`, `MDHAPS_PORT_SEARCH`                                              | `1` لتثبيت Meilisearch محليًا و`0` لتخطيه.                                                                                                             |
| `MDHAPS_ANALYTICS`, `MDHAPS_PORT_ANALYTICS`                                        | على Linux فقط. `1` لتثبيت ClickHouse و`0` لتخطيه.                                                                                                      |
| `MDHAPS_HTTPS`, `MDHAPS_LE_EMAIL`                                                  | اضبط `1` وعنوان اتصال لإصدار الشهادة تلقائيًا.                                                                                                         |
| `MDHAPS_OFFSITE_DIR`, `MDHAPS_BACKUP_KEY_FILE`                                     | مجلد أرشيف خارجي وملف مفتاح خاص منفصل. راجع [الاستعادة](recovery.md).                                                                                  |

على Linux مرّر المتغيرات الإضافية عبر بيئة التجهيز أو أضف أسماءها إلى `sudo --preserve-env`. مرّر الأسرار من خطوة محمية في المهمة فقط. راجع ملف `core/api/.env` المولّد وصلاحيات الملفات دون طباعة الأسرار في CI. احتفظ بنسخة من الإعدادات التي تُمرّر عبر بيئة الخدمة وحدها.

على خادم جديد يتخطى `MDHAPS_SEARCH=0` تثبيت Meilisearch محليًا ويكتب `SEARCH_ENABLED=false` في `core/api/.env`. التثبيت المحلي الجديد يعطّل البحث أيضًا. يبقى البحث مفعّلًا إذا غاب هذا الإعداد. لاستخدام مزوّد خارجي اضبط `SEARCH_ENABLED=true` وهيّئ [البحث](search.md). أعد تشغيل API ونفّذ `python scripts/reindex_search.py` من `core/api`.

عند التشغيل المحلي يقرأ `node start.js` القالب النشط. مع Studio يضبط `THEME_RUNTIME_URL=http://127.0.0.1:3012/api/theme-runtime` ويفرّغ `THEME_REVALIDATE_URL`. يستخدم Default المسار `/api/revalidate` على المنفذ `3010`. لتغيير المنفذ اضبط `THEME_PORT`. أعد التشغيل بعد تبديل القالب.

## الجاهزية والمراقبة

استبدل أصل المثال في هذه الأوامر. نفّذ الفحص العام من خارج شبكة الموقع أيضًا. تحقق من شهادة TLS وإعادة التوجيه من HTTP قبل تسجيل الدخول. يتطلب دخول المسؤول في الموقع الفعلي HTTPS ومطابقة الأصل تمامًا لقيمة في `ADMIN_ORIGINS`.

```bash
cd /var/www/mdhaps
curl -fsS https://cms.example.org/api/health/ready
curl -fsS https://cms.example.org/api/health/editorial
core/api/venv/bin/python deploy/operations/monitor.py public --url https://cms.example.org
```

```powershell
Set-Location C:\Sites\mdhaps
Invoke-RestMethod https://cms.example.org/api/health/ready
Invoke-RestMethod https://cms.example.org/api/health/editorial
.\core\api\venv\Scripts\python.exe deploy\operations\monitor.py public --url https://cms.example.org
```

- افحص `/api/health/live` لعملية API و`/api/health/ready` للجاهزية العامة و`/api/health/editorial` لقاعدة البيانات ومخزن الجلسات. قد يمنع تعطل Redis المحررين من العمل بينما تظل الصفحات متاحة للقراء.
- سجّل الدخول عبر `/admin/login` وتحقق من رفع ملف ومن صفحة مترجمة. افحص فهرس البحث إن كان مفعّلًا. تأكد من أن الصفحة المفقودة تعيد HTTP 404. اقتصر في الاعتماد والمزامنة على [الإضافات](plugins.md) التي راجعتها.
- استخدم `/api/health/operations` لفحص قوائم الانتظار وسلامة قاعدة البيانات. لا تمنح مفتاح المراقبة إلا `operations:read`. احفظ إعدادات المراقبة خارج الموقع واحصر الوصول فيها بحساب المراقبة. نفّذ `test-alert` لفحص التسليم وشغّل `check` حسب جدول. ينشئ وضع `accept` محتوى تجريبيًا عامًا ويحذفه، لذا استخدم موقع تجهيز معزولًا. يُفحص البحث عند تفعيله فقط.

مثال لملف مراقبة على Linux. على Windows استبدل المسارات المطلقة بمسارات محلية مثل `C:/Sites/mdhaps`. أعدّ علامة النسخ الاحتياطي الخارجي أولًا. استبدل جميع القيم المؤقتة واستخدم مستقبِل تنبيهات فعليًا.

```json
{
  "MDHAPS_MONITOR_URL": "https://cms.example.org",
  "MDHAPS_MONITOR_OWNER": "ops-on-call",
  "MDHAPS_MONITOR_ALERT_URL": "https://alerts.example.org/replace-me",
  "MDHAPS_MONITOR_API_KEY": "replace-me",
  "MDHAPS_MONITOR_DISK": "/var/www/mdhaps",
  "MDHAPS_MONITOR_BACKUP_MARKER": "/var/www/mdhaps/config/.last-offsite-backup.json",
  "MDHAPS_MONITOR_STATE": "/var/lib/mdhaps-monitor/incidents.json"
}
```

```bash
core/api/venv/bin/python deploy/operations/monitor.py test-alert --config /etc/mdhaps/monitor.json --config-only
core/api/venv/bin/python deploy/operations/monitor.py check --config /etc/mdhaps/monitor.json --config-only
```

```powershell
.\core\api\venv\Scripts\python.exe deploy\operations\monitor.py test-alert --config C:\Ops\monitor.json --config-only
.\core\api\venv\Scripts\python.exe deploy\operations\monitor.py check --config C:\Ops\monitor.json --config-only
```

## تحديث خادم يعمل

1. تحقق من المساحة الحرة وإصدارات الأدوات وآخر أرشيف صالح للاستعادة. سجّل معرّف التثبيت الحالي في Git أو مجلد الإصدار. علّق الكتابة وانتظر انتهاء مهام النسخ الاحتياطي. اختبر على نسخة تجهيز أولًا. قِس مدة الترحيل `032` على نسخة من الموقع. أوقف عمليات الكتابة أثناء الترقية ووفّر مساحة على القرص للنسخة الاحتياطية وفهرس الوسوم.
2. استخرج الإصدار الجديد في مجلد منفصل وشغّل أداة التحديث من الموقع المثبّت. اضبط `MDHAPS_SOURCE_DIR` على المجلد الذي يحوي شجرة المصدر الجديدة. ينشئ التحديث افتراضيًا أرشيف `before-update`. قد توقف البرامج النصية الخدمات وترحّل قاعدة البيانات وتعيد بناء التطبيقات وتحدّث فهرس البحث.
3. أعد فحوص الجاهزية وتسجيل الدخول الفعلي. تأكد من استئناف النسخ الاحتياطي المجدول والمراقبة. عند فشل التحديث أبقِ الزيارات معلّقة واتبع [الاستعادة](recovery.md).

```bash
sudo MDHAPS_SOURCE_DIR=/srv/releases/mdhaps-2.0.0-rc.1 bash /var/www/mdhaps/deploy/installers/update.sh
```

```powershell
$env:MDHAPS_SOURCE_DIR = 'C:\Releases\mdhaps-2.0.0-rc.1'
& 'C:\Sites\mdhaps\deploy\installers\update.ps1'
```

إذا كان التثبيت يتابع Git مباشرةً فألغِ ضبط `MDHAPS_SOURCE_DIR` واستخدم أداة التحديث نفسها مع `--ref` على Linux أو `-Ref` على Windows متبوعًا بوسم أو معرّف تغيير تمت مراجعته. تستخدم النسخة المحلية مسار المصدر المحفوظ إذا لم يُحدّد مسار جديد. لتغيير العنوان العام لفحوص التحديث اضبط `MDHAPS_SITE_URL`.

لبناء صورة الواجهة البرمجية المستقلة نفّذ الأمر من جذر المشروع. يستخدم المثال Python 3.12. خصّص وحدات تخزين دائمة للبيانات والإعدادات والملفات المرفوعة والنسخ الاحتياطية. مرّر إعدادات الاتصال والمفتاحين السريين عبر متغيرات البيئة. يشغّل مثال خدمة Linux الملف `core/api/start.sh` مع `ENVIRONMENT=production`. بعد إعادة التشغيل افحص `GET /api/health/ready`. يُتوقع HTTP 503 عند تعذّر الاتصال بقاعدة البيانات.

```sh
docker build -t mdhaps-api:2.0.0-rc.1 -f core/api/Dockerfile .
```

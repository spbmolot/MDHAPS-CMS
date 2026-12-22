# فحوص الإصدار ومهام المناوبة

شغّل `deploy/operations/monitor.py` باستخدام Python 3.11+ و`httpx` من بيئة API. اختبر عنوان HTTPS العام من جهاز مستقل خارج شبكة الموقع. تتحقق جميع الأوضاع من الشهادة واسم المضيف. لهيئة تصديق داخلية حدّد `--ca-file /path/to/ca.pem`. يجب أن يغطي الملف أيضًا مستقبِل التنبيهات. يُسمح بالخيار الصريح `--allow-loopback-http` للاختبار المحلي على `127.0.0.1` أو `::1` أو `localhost`.

## مجمّع اتصالات PostgreSQL

يتضمن رد `GET /api/health/operations` القسم `database_pool`. يعيد طلب `GET /api/health/operations/pool` بصلاحية `operations:read` هذا القسم وحده دون فحص الشبكة للبحث والذاكرة المؤقتة. في SQLite تكون القيمة `null`. استعلم من العمليات مباشرةً أو جمّع النتائج حسب المثيل ومعرّف العملية PID. تستخدم طلبات الفحص أيضًا قاعدة البيانات للتحقق من الصلاحيات. عند نفاد الاتصالات راقب عدد ردود HTTP 503 ورسائل `Database pool timeout` في السجلات أيضًا.

- يحدّد `size` العدد المعتاد للاتصالات. يشمل `in_use` و`peak_in_use` الاتصالات الإضافية. يعرض `waiting` عدد العملاء المنتظرين الآن. يراكم `timeouts` حالات الفشل لانقضاء المهلة.
- يقيس `acquire` كامل محاولة الحصول على اتصال بما فيها الإنشاء والتحقق من توفر قاعدة البيانات. يقيس `wait` الانتظار المانع فقط عند امتلاء المجمّع بما فيه الإلغاء وانقضاء المهلة. يحتوي كل قسم على `total_ms` و`max_ms` ومصفوفة التكرارات المنفصلة `counts`. الحدود العليا في `bounds_ms` شاملة. تحصي الخانة الأخيرة القيم المتجاوزة لآخر حد.
- العدادات خاصة بالعملية. احسب الفرق بين لقطتين للعملية نفسها ثم اجمع الفئات المتطابقة عبر العمليات. تعطي المئينات المحسوبة بهذه الطريقة حدودًا عليا. ابدأ سلسلة جديدة بعد إعادة التشغيل. انظر [اختبارات التجميع في بيئة الحمل](../../tests/load/test_metrics.py).

ميزانية الاتصالات هي `processes × (DB_POOL_SIZE + DB_POOL_MAX_OVERFLOW)`. القيم الافتراضية 10 + 20 لكل عملية. اترك سعة في PostgreSQL للترحيل والنسخ الاحتياطي والمراقبة وتشغيل الإصدارين معًا أثناء الانتقال. عند انتهاء `DB_POOL_TIMEOUT_SECONDS` (افتراضيًا 30 ثانية) تعيد API الرمز 503 مع `Retry-After: 1`. افحص النسخة الحالية للسجل قبل تكرار طلب كتابة.

## اختبارات القبول

نفّذ من جذر الإصدار. في رد JSON الناجح تأخذ `status` القيمة `ok`. داخل `checks` تعني `null` نجاح الفحص. يعيد أي فشل رمز خروج غير صفري.

```sh
python deploy/operations/monitor.py public --url https://cms.example.org
python deploy/operations/monitor.py accept --url https://stage.example.org
python deploy/operations/monitor.py peak --url https://stage.example.org --rps 5 --seconds 20 --concurrency 4 --p95-ms 1000
```

- يفحص `public` الصفحة الرئيسية والدخول عبر `/admin` ونموذج `/admin/login` والبرامج النصية وأوراق الأنماط المحلية لبنيتي Next.js وحالة HTTP والتبعيات في `/api/health/ready` و`/api/health/editorial`. تستخدم جميع الطلبات GET. تحقق أيضًا من تنفيذ JavaScript في متصفح باستخدام Playwright.
- يسجّل `accept` الدخول بجلسة ملفات تعريف الارتباط بعد نجاح `public` ويتحقق من المستخدم قبل تحديث الجلسة وبعده وينشر مادة فريدة من نوع `post` ويقرأها دون مصادقة عبر API و`/blog/{slug}` وينتظر المعرّف النصي المطابق في البحث. يحذف السجل بعدها ويتحقق من HTTP 404 عبر API وينهي الجلسة. يحدّد `MDHAPS_MONITOR_SEARCH_TIMEOUT` مهلة البحث بالثواني وقيمتها الافتراضية 30. استخدم بيئة معزولة بالسمة الافتراضية ومستقبِلات اختبار لخطافات الويب. النشر ظاهر للقراء ويشغّل الإضافات ويترك سجلات تدقيق. مرّر `MDHAPS_MONITOR_EMAIL` و`MDHAPS_MONITOR_PASSWORD` لمحرر مخصص ضمن أسرار العملية لهذا التشغيل وحده. إذا ظهرت `verify cleanup of probe-…` فتحقق يدويًا من السجل ذي المعرّف المذكور.
- شغّل `peak` منفصلًا في بيئة اختبار معتمدة. أدخل المعدل الإجمالي المتوقع والحد المستهدف لـ p95 للموقع. يتناوب الأمر بين طلبات GET للصفحة الرئيسية ونموذج الدخول و`/api/content/post?limit=1` و`/api/health/live`. النطاقات 1–100 طلب في الثانية و1–20 طلبًا متزامنًا و1–120 ثانية. يتضمن التقرير المعدل الفعلي وp50 وp95 وp99 بالمللي ثانية. يفشل الفحص إذا فات موعد طلب لانشغال العميل أو كان الرد فارغًا أو اختلفت حالة HTTP عن 200 أو وقع خطأ شبكة أو تجاوز p95 الحد. المثال تشغيل مرجعي. لتحديد السعة الحقيقية استخدم بيانات زيارات فعلية واختبارًا ممتدًا.

## المراقبة الدورية

يتولى المهندس المناوب المحدد في `MDHAPS_MONITOR_OWNER` الاستجابة الأولى. اضبط مستقبِل HTTPS على قناة مناوبة عاملة قبل تفعيل التنبيهات. يتحقق المناوب من التسليم ويبلغ المحرر بقيود النشر ويصعّد المشكلة إلى مسؤول الخدمة. اتفقوا على مواعيد التصعيد وراقبوا الفحوص الفائتة بصورة مستقلة عن الموقع.

احفظ الإعدادات خارج المستودع ومجلدات الإصدار واحصر القراءة بحساب المراقبة. يرد أدناه مثال لـ `/etc/mdhaps/monitor.json`. على Windows استخدم مسارات مطلقة بشرطات مائلة للأمام مثل `D:/Sites/mdhaps/config/.last-offsite-backup.json`. تتجاوز متغيرات البيئة حقول JSON بالاسم نفسه. للوسائط `--url` و`--ca-file` و`--config` الأولوية.

```json
{
  "MDHAPS_MONITOR_URL": "https://cms.example.org",
  "MDHAPS_MONITOR_OWNER": "ops-on-call",
  "MDHAPS_MONITOR_ALERT_URL": "https://alerts.example.org/incoming/replace-me",
  "MDHAPS_MONITOR_API_KEY": "replace-with-operations-read-key",
  "MDHAPS_MONITOR_DISK": "/var/www/mdhaps",
  "MDHAPS_MONITOR_BACKUP_MARKER": "/var/www/mdhaps/config/.last-offsite-backup.json",
  "MDHAPS_MONITOR_STATE": "/var/lib/mdhaps-monitor/incidents.json"
}
```

أصدر مفتاحًا بصلاحية `operations:read` فقط. يُرسل في ترويسة `X-API-Key` لطلب `GET /api/health/operations` وحده. لا تتطلب الفحوص الدورية كلمة مرور المحرر أو قراءة محتويات النسخ الاحتياطية. يشير `DISK` و`BACKUP_MARKER` إلى نظام ملفات جهاز المراقبة. شغّل `check` على خادم الموقع أو اربط وحدة البيانات وملف العلامة للقراءة فقط. شغّل `public` خارجيًا على مضيف مستقل ونبّه حسب رمز الخروج. قد لا يكشف الاختبار المحلي مشكلات التوجيه الخارجي كلها.

```sh
export MDHAPS_MONITOR_CONFIG=/etc/mdhaps/monitor.json
python deploy/operations/monitor.py test-alert
python deploy/operations/monitor.py check
```

يرسل `test-alert` طلبي POST **فعليين** إلى المستقبِل المضبوط مع `test: true` والحالتين `firing` و`resolved`. تأكد من أن المهندس يرى فتح الحادث وإغلاقه. للاختبار دون إرسال خارجي نفّذ من `core/api` الأمر `python -m pytest tests/test_operations_monitor.py`. يستخدم مستقبِل HTTPS محليًا بشهادة مؤقتة ويشمل فشل التسليم وإعادة المحاولة.

جدوِل `check --config /etc/mdhaps/monitor.json` كل دقيقة دون تداخل التشغيلات. استخدم ملف حالة مستقلًا لكل موقع. عند أول فشل وعند التعافي يتلقى المستقبِل JSON بالحقول `site` و`owner` و`check` و`status` و`detail` و`runbook` و`timestamp` و`test`. يؤكد HTTP 2xx التسليم. تُسجل انتقالات الحالة المقبولة بصورة ذرية. إذا لم يستجب المستقبِل واستمرت الحالة يُعاد التسليم في الفحص التالي. لا يؤدي فقدان الوصول إلى مقاييس التشغيل إلى إغلاق حوادثها المفتوحة.

## إعداد المجدول

يمكن للمشغّل تفعيل الجدولة على جهاز موثوق. ينفّذ المثالان `check` وحده ويقرآن الإعدادات من ملف خاص باستخدام `--config-only` ويتجاهلان تجاوزات البيئة. أدخل المسارات الحقيقية للمفسّر والبرنامج والإعدادات. لا تضع كلمات المرور والمفاتيح في وصف المهمة أو ملفات الوحدات أو سطر الأوامر. أدخل قيمك في **نسخة** من [مثال JSON](../../deploy/operations/monitor.example.json). افحص `test-alert` و`check` قبل تفعيل الجدول.

### Linux

أنشئ حساب نظام مخصصًا ومجموعة بالاسم ذاته `mdhaps-monitor` دون دخول تفاعلي. لملف `/etc/mdhaps/monitor.json` اضبط المالك على `root:mdhaps-monitor` والصلاحيات على `0640` واسمح للمجموعة باجتياز المجلد. تأكّد من أن الخدمة تستطيع قراءة علامة النسخة الخارجية وتشغيل Python من البيئة الافتراضية. ينشئ systemd مجلد حالة خاصًا في `/var/lib/mdhaps-monitor`. نفّذ هذه الأوامر من جذر التثبيت على المضيف المختار.

```sh
sudo install -m 0644 deploy/operations/mdhaps-monitor.service deploy/operations/mdhaps-monitor.timer /etc/systemd/system/
sudo systemd-analyze verify /etc/systemd/system/mdhaps-monitor.service /etc/systemd/system/mdhaps-monitor.timer
sudo systemctl daemon-reload
sudo systemctl enable --now mdhaps-monitor.timer
systemctl list-timers mdhaps-monitor.timer
sudo journalctl -u mdhaps-monitor.service -n 10
```

يبدأ المؤقت بعد 30 ثانية من الإقلاع ثم بعد دقيقة من انتهاء الفحص السابق. لإيقاف الجدولة نفّذ `sudo systemctl disable --now mdhaps-monitor.timer`.

### Windows

يفترض قالب [mdhaps-monitor.xml](../../deploy/operations/mdhaps-monitor.xml) التثبيت في `C:\Sites\mdhaps`. أنشئ `C:\ProgramData\MDHAPS\monitor.json` واضبط `DISK` و`BACKUP_MARKER` لموقعك و`STATE` في مجلد مستقل مثل `C:/ProgramData/MDHAPS/state/incidents.json`. احصر قائمة صلاحيات الإعدادات بالمسؤولين و`LOCAL SERVICE` (المعرّف SID `S-1-5-19`، قراءة). امنح الخدمة حق قراءة العلامة والتعديل في مجلد الحالة فقط. تحقق من المسارات قبل تنفيذ الأوامر في PowerShell بصلاحيات المسؤول.

```powershell
$definition = Get-Content -Raw -Encoding UTF8 deploy/operations/mdhaps-monitor.xml
Register-ScheduledTask -TaskName 'MDHAPS-Monitor' -Xml $definition
Get-ScheduledTaskInfo -TaskName 'MDHAPS-Monitor'
```

تتكرر المهمة كل دقيقة وتتخطى التشغيل إذا كان الفحص السابق مستمرًا. يظهر آخر رمز خروج في `LastTaskResult`. أوقف الجدولة عبر `Disable-ScheduledTask -TaskName 'MDHAPS-Monitor'`.

## الاستجابة للحوادث

يعرض الجدول لواحق المتغيرات `MDHAPS_MONITOR_*`. اضبط الحدود على أعداد صحيحة موجبة.

| الفحص                                                                                | الشرط الافتراضي وإجراء المناوب                                                                                                                                                                                                                   |
| --------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `site`                                                                   | تحقق من DNS والشهادة من شبكة خارجية. افحص الوكيل وخدمة السمة وتوفر موارد `/_next/static/` للإصدار الحالي.                                                                                                                              |
| `admin`                                                                 | افحص توجيه `/admin` ونموذج الدخول و`/admin/_next/static/`. أعد بناء لوحة الإدارة مع `ADMIN_BASE_PATH=/admin` إذا أشارت عناوين الموارد إلى الجذر.                                                                                            |
| `api`                                                                     | افحص API وPostgreSQL والترحيل المطبّق. إذا فشل التحديث فأبقِ الزيارات معلّقة واتبع [خطة التراجع](recovery.md).                                                                                                        |
| `editorial`, `redis`                                | افحص اتصال API بـ Redis والقاعدة. استعد مخزن الجلسات وأعد فحص التحرير. افحص الوصول العام بصورة مستقلة.                                                                                                               |
| `operations`                                                       | راجع API وصلاحيات المفتاح ومُصدره. للرمزين 401/403 تحقق من انتهاء صلاحية المفتاح أو إلغائه.                                                                                                                                    |
| `scheduler`                                                         | بلغ تأخر النشر أو الإزالة `SCHEDULER_LAG` (120 ثانية). افحص الساعة واتصال المجدول بالقاعدة وسجلاته وحالة السجلات المتأخرة.                                                                            |
| `search`, `theme`, `meilisearch` | البحث غير متاح أو بلغت إحدى القوائم `QUEUE_LIMIT` (100 مهمة) أو انتظرت أقدم مهمة `QUEUE_AGE` (300 ثانية). افحص Meilisearch ومسار إعادة التحقق وسجلات API ثم [افحص القائمة وأعد محاولة المهام](troubleshooting.md).                               |
| `webhooks`                                                           | وقع فشل نهائي خلال الساعة الأخيرة أو هناك `WEBHOOK_LIMIT` (100 عملية تسليم بما فيها المحاولات المتكررة) قيد الانتظار. افحص ردود المستقبِل في سجل التسليم واستعد المعالج. نسّق إعادة المحاولة مع المستقبِل لمنع تكرار التنفيذ.            |
| `disk`                                                                   | المتاح أقل من `DISK_MIN_PERCENT` (10%) من الوحدة. افحص نمو الملفات وتدويرها ووسّع الوحدة واحتفظ بنسخة متحقق منها قبل التنظيف.                                                                                                                  |
| `backup`                                                               | علامة النسخة الخارجية المتحقق منها مفقودة أو تالفة أو مؤرخة بالمستقبل أو بلغ عمرها `BACKUP_MAX_HOURS` (30 ساعة). افحص سجل النسخ والوقت وتوفر التخزين ثم [أعد التصدير واختبر الاستعادة](recovery.md). |
| `test`, `alerts`                                                           | أكّد تسليم رسالتي الاختبار. عند الفشل تحقق من TLS وعنوان المستقبِل وصلاحية كتابة الحالة وتوفر قناة التنبيه.                                                                                                                   |

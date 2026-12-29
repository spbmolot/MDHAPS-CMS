# बैकअप, बहाली और पिछले संस्करण पर वापसी

साइट के बैकअप में डेटाबेस, WebP संस्करणों समेत अपलोड, कॉन्फ़िगरेशन, `approved.json` सहित स्थानीय प्लगइन और उपलब्ध होने पर `core/api/.env` की `api.env` नाम की प्रति होती है। इसे निजी रखें। सोर्स रिलीज़ या सटीक Git कमिट, सेवा की सेटिंग, प्रमाणपत्र और फ़ाइल के बाहर दिए गए सभी गोपनीय मान अलग से सहेजें। Redis, ClickHouse और बाहरी स्टोरेज की बहाली की अलग योजना बनाएँ। खोज इंडेक्स सामग्री से दोबारा बनता है।

## आर्काइव बनाना और जाँचना

बैकअप ऑपरेटर के तौर पर चलाएँ। कमांड सेवा इंस्टॉलर के डिफ़ॉल्ट स्थान इस्तेमाल करते हैं। विकास के लिए चेकआउट में `core/api` से चलाएँ और जड़ फ़ोल्डर के `.venv` का इंटरप्रेटर इस्तेमाल करें। माइग्रेशन के लिए एक समय का सुसंगत स्नैपशॉट बनाने से पहले API, बैकग्राउंड कार्यों और प्लगइन होस्ट समेत डेटा लिखने वाली सभी प्रक्रियाएँ रोकें। लाइव साइट के तय बैकअप में फ़ाइलों और डेटाबेस की पंक्तियों के समय में थोड़ा अंतर हो सकता है।

उदाहरण के आर्काइव पथ की जगह निर्माण लॉग में दर्ज सटीक नाम दें। `verify` साइट का डेटा बदले बिना आर्काइव पढ़ता है। `--match-release` के लिए API और माइग्रेशन फ़ाइलों का मेल ज़रूरी है। ज़रूरत हो तो `--expected-revision` के साथ इसी आर्काइव के लिए दर्ज रिविज़न दें।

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

- `--keep` हर लेबल पर अलग से लागू होता है। रात का कार्य बिना लेबल के 14 आर्काइव रखता है। अपडेट में `before-update` की 10 प्रतियाँ रखी जाती हैं। `--keep 0` उस कमांड के लिए पुरानी प्रतियाँ हटाना बंद कर देता है। `pre-restore` की प्रतियों और रिलीज़ स्नैपशॉट की डिस्क खपत पर नज़र रखें।
- Linux पर `mdhaps-backup.timer` और Windows पर `MDHAPS backup` का शेड्यूल किया गया कार्य जाँचें। पिछला निष्पादन और डिस्क की खाली जगह देखें। सिर्फ़ शेड्यूल होने से बैकअप की सफलता साबित नहीं होती।
- प्लगइन का स्थान अलग हो तो सबकमांड से पहले `--plugins-dir` दें और शेड्यूल, निर्माण और बहाली के कमांड में एक ही स्थान रखें। पुराना फ़ॉर्मैट 1 स्थानीय प्लगइन फ़ाइलें नहीं बदलता। उनकी अलग प्रति रखें।

## बाहरी स्टोरेज

1. इस साइट के लिए अलग गंतव्य माउंट करें। सुनिश्चित करें कि बैकअप सेवा सही वॉल्यूम तक पहुँच सकती है। इसके बाद ही माउंट किए गए फ़ोल्डर में खाली मार्कर `.mdhaps-offsite` बनाएँ। इससे माउंट गायब होने का पता चलता है।
2. इंस्टॉलेशन, डेटा फ़ोल्डरों और दोनों बैकअप स्थानों से बाहर निजी कुंजी के लिए फ़ोल्डर तैयार करें। `keygen` एक बार चलाएँ। कुंजी की स्वतंत्र सुरक्षित प्रति रखें। जब तक संबंधित आर्काइव चाहिए तब तक पुरानी कुंजियाँ सँभालकर रखें।
3. दोनों पूर्ण पथ `core/api/.env` में दें। Windows पर ऐसा पथ चुनें जो शेड्यूल किए गए कार्य की पहुँच में हो। ज़रूरत हो तो UNC पथ दें। दोनों सेटिंग खाली होने पर बैकअप स्थानीय ही रहता है। कुंजी या मार्कर न मिलने या कॉन्फ़िगरेशन अधूरा होने पर बैकअप विफल होता है।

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

दोबारा बैकअप बनाएँ। बाहरी स्टोरेज में एन्क्रिप्ट की गई `.tar.gz.enc` फ़ाइल की पुष्टि करें और `config/.last-offsite-backup.json` जाँचें। स्थानीय `.tar.gz` अब भी संवेदनशील है। अलग रखी कुंजी से बाहरी प्रति की बहाली जाँचें। स्थानीय माउंट पॉइंट से ही यह साबित नहीं होता कि दूसरे कंप्यूटर पर प्रति मौजूद है।

## अलग गंतव्य पर बहाली

1. आर्काइव से मेल खाता विश्वसनीय सोर्स कोड, तैयार Python एनवायरनमेंट, खाली डेटा फ़ोल्डर और वही डेटाबेस इंजन इस्तेमाल करें। मूल साइट और डेटाबेस सुरक्षित रखें। PostgreSQL के लिए अलग खाली डेटाबेस तैयार करें और `pg_dump`, `pg_restore` व `psql` उपलब्ध रखें। बहाली से पहले `init_db.py` न चलाएँ। आर्काइव निकालने और डेटा फ़ोल्डरों की प्रतियों के लिए अस्थायी जगह रखें।
2. बहाली के गंतव्य को ऑफ़लाइन रखें। API और प्लगइन होस्ट रोकें। तय समय पर डेटा लिखना, बाहर जाने वाली सूचनाएँ और इंटीग्रेशन बंद करें। परीक्षण के लिए अलग Redis और खोज सेवा सेट करें। परीक्षण इंस्टॉलेशन को कभी भी लाइव डेटाबेस से न जोड़ें।
3. गंतव्य पर आर्काइव जाँचें। एन्क्रिप्ट किए आर्काइव के लिए `MDHAPS_BACKUP_KEY_FILE` से सही कुंजी दें। आर्काइव की सेटिंग चाहिए तो साइट से बाहर नई निजी फ़ाइल के साथ `verify --extract-env` इस्तेमाल करें। गंतव्य की `core/api/.env` लिखने से पहले लॉगिन विवरण, पथ और URL जाँचकर बदलें। बहाली का कमांड यह फ़ाइल सुरक्षित रखता है।
4. अगले कमांड गंतव्य का डेटाबेस और प्रबंधित डेटा फ़ोल्डर बदल देंगे। पहले पथ और आर्काइव जाँचें। अपने आप बनने वाला सुरक्षा बैकअप चालू रखें। PostgreSQL का स्कीमा आर्काइव के रिविज़न से अलग हो तो खाली डेटाबेस में बहाल करें। किसी दूसरी रिलीज़ के आर्काइव के लिए पहले उसी का सोर्स कोड तैयार करें।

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

## विफल अपडेट के बाद पिछले संस्करण पर वापसी

ट्रैफ़िक रोके रखें। डेटा लिखने वाली सभी प्रक्रियाएँ रोकें और बैकअप कार्य पूरे होने दें। प्रभावित सर्वर पर अपडेट लॉग में बताए गए सत्यापित `before-update` आर्काइव और पिछले सोर्स स्नैपशॉट का इस्तेमाल करें। अगले उदाहरण स्थानीय सोर्स से इंस्टॉलेशन, स्पष्ट रूप से चुने और जाँचे गए आर्काइव, सही गंतव्य सेटिंग और एक अतिरिक्त सत्यापित बैकअप पर आधारित हैं। PostgreSQL में स्कीमा संस्करण बदलने पर बहाली से पहले अलग खाली डेटाबेस चुनें। मौजूदा कोड पिछली रिलीज़ से अलग हो सकता है, इसलिए उसी स्थान पर बहाली से पहले मेल खाते कोड के साथ अलग जाँच करें।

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

Git इंस्टॉलेशन में रिलीज़ फ़ोल्डर की जगह पुराना कमिट इस्तेमाल होता है। उस स्थिति में ऊपर की सोर्स फ़ोल्डर वाली जाँच न चलाएँ। सही डेटा बहाल करने के बाद `MDHAPS_SOURCE_DIR` हटाएँ और इंस्टॉल किए गए अपडेटर को `--ref COMMIT --no-backup` या `-Ref COMMIT -NoBackup` के साथ चलाएँ। `COMMIT` की जगह दर्ज किया गया पहचानकर्ता दें। ये विकल्प अपडेटर का बैकअप छोड़ते हैं, इसलिए इन्हें सत्यापित बहाली प्रति होने पर ही इस्तेमाल करें।

## बहाली की पुष्टि

डेटा फ़ोल्डरों में सेवा की पहुँच जाँचें और कॉन्फ़िगरेशन के गोपनीय मान सुरक्षित रखें। [सर्वर की तैयारी](production.md), एडमिन साइन-इन, अनूदित प्रकाशन, मीडिया URL, प्लगइन की मंज़ूरी, खोज और अगला बैकअप जाँचें। खोज चालू है और अपडेटर ने इंडेक्स दोबारा नहीं बनाया है तो गंतव्य के एनवायरनमेंट में `core/api` से `python scripts/reindex_search.py` चलाएँ। पिछले ज्ञात प्रकाशन से डेटा मिलाएँ। ट्रैफ़िक फिर शुरू करने से पहले स्नैपशॉट का समय और बहाली में लगा समय दर्ज करें।

## मूल फ़ाइलों की जाँच

बैकअप बनाते, जाँचते और बहाल करते समय सिस्टम मूल फ़ाइलों का मिलान SQLite या PostgreSQL स्नैपशॉट में दर्ज मीडिया से करता है। वह फ़ाइल की मौजूदगी, आकार और उपलब्ध होने पर `SHA-256` की जाँच करता है। अंतर मिलने पर पुराने बैकअप हटाने से पहले ही नया बैकअप अस्वीकार हो जाता है। डेटा लिखना रोकें, फिर से बैकअप बनाएँ और बहाली अलग परिवेश में जाँचें।

पहली बार SQLite बहाल करते समय डिफ़ॉल्ट प्लगइन फ़ोल्डर में बिना बदली `plugins/README.md` और खाली `.gitkeep` फ़ाइलें रह सकती हैं। अगर और डेटा है तो उसे सुरक्षित रखें और बहाली के लिए खाली फ़ोल्डर चुनें।

# सर्वर पर इंस्टॉलेशन, अपडेट और निगरानी

**`2.0.0-rc.1` अभी प्रकाशित नहीं हुआ है। केवल अलग रखी गई परीक्षण प्रति का इस्तेमाल करें। अपडेट से पहले पुराना कोड सहेजें, डेटा का बैकअप लें और वापस लौटने की प्रक्रिया आज़माएँ।**

सेवाओं के इंस्टॉलर ऐसे अलग सर्वर पर चलाएँ जहाँ साइट, सेवा नाम, चुने हुए पोर्ट और प्रॉक्सी का कॉन्फ़िगरेशन MDHAPS के नियंत्रण में हो। वर्कस्टेशन पर [स्थानीय इंस्टॉलर](installation.md) इस्तेमाल करें। मौजूदा इंस्टॉलेशन में बदलाव से पहले रखरखाव का समय तय करें और [जाँचा हुआ बैकअप](recovery.md) तैयार रखें।

## शुरू करने से पहले

1. `apt-get` और `systemd` वाला Ubuntu या Debian तैयार करें या एडमिनिस्ट्रेटर अधिकारों वाला Windows Server चुनें। सिस्टम पर Python `3.12` उपलब्ध होना चाहिए। बिल्ड के लिए Node.js `>=24.24.0 <25` और pnpm `8.15.0` चाहिए। इंस्टॉलर सिस्टम पैकेज भी इंस्टॉल कर सकते हैं, इसलिए एडमिनिस्ट्रेटर के तौर पर चलाने से पहले उनकी समीक्षा करें।
2. डोमेन को इस होस्ट से जोड़ें। पोर्ट `80` और `443` पर ट्रैफ़िक की अनुमति दें और IPv4 व IPv6 दोनों के रिकॉर्ड जाँचें। आंतरिक पोर्ट स्थानीय प्रक्रियाओं के लिए आरक्षित रखें। अगर प्रॉक्सी या लोड बैलेंसर पर TLS कनेक्शन पहले ही समाप्त होता है तो ट्रैफ़िक खोलने से पहले उसका ओरिजिन और फ़ॉरवर्डिंग कॉन्फ़िगरेशन समायोजित करें।
3. ब्राउज़र सत्रों के लिए अलग Redis तैयार करें। Linux पर Redis स्थानीय रूप से इंस्टॉल होता है। Windows पर डिफ़ॉल्ट रूप से `127.0.0.1:6379` या `MDHAPS_REDIS_URL` पर मौजूद सर्वर इस्तेमाल होता है। वैकल्पिक `MDHAPS_REDIS=1` से Memurai Developer चुना जाता है, जो केवल विकास या परीक्षण के लिए है। [विक्रेता के आम सवाल](https://www.memurai.com/faq) देखें।
4. छोटी साइट के लिए SQLite चुनें या खाली PostgreSQL डेटाबेस, उसका स्वामी और संगत क्लाइंट टूल तैयार करें। कोई भी सर्वर इंस्टॉलर आपके लिए PostgreSQL डेटाबेस नहीं बनाता। निर्भरताओं, बिल्ड, अपलोड, अस्थायी बहाली और बैकअप के लिए जगह की योजना बनाएँ।
5. रिलीज़ का चेकसम जाँचें और कोड गंतव्य से अलग फ़ोल्डर में निकालें। यह रिलीज़ उपलब्ध रखें। निजी रिपॉज़िटरी के लिए विश्वसनीय चेकआउट इस्तेमाल करें और उसका पथ `MDHAPS_SOURCE_DIR` से दें। रिपॉज़िटरी के URL में कभी भी एक्सेस टोकन न डालें।

## nginx और systemd के साथ Linux

सोर्स फ़ोल्डर से चलाएँ। इंटरैक्टिव इंस्टॉलर गंतव्य, डोमेन, पोर्ट, सेवाएँ, डेटाबेस और एडमिनिस्ट्रेटर के लॉगिन विवरण पूछता है। डिफ़ॉल्ट गंतव्य `/var/www/mdhaps` है।

```bash
sudo MDHAPS_SOURCE_DIR="$PWD" bash deploy/installers/install.sh
```

स्वचालित इंस्टॉलेशन के लिए सुरक्षित जॉब वेरिएबल से `MDHAPS_ADMIN_PASSWORD` दें। उदाहरण में डोमेन और पता बदलें। अगला कमांड Certbot के ज़रिए Let's Encrypt प्रमाणपत्र का अनुरोध करता है, खोज चालू करता है और ClickHouse बंद रखता है। हर साइट पर इंस्टॉलेशन की एक ही विधि इस्तेमाल करें।

```bash
sudo --preserve-env=MDHAPS_ADMIN_PASSWORD \
  MDHAPS_NONINTERACTIVE=1 MDHAPS_SOURCE_DIR="$PWD" \
  MDHAPS_INSTALL_DIR=/var/www/mdhaps MDHAPS_DOMAIN=cms.example.org \
  MDHAPS_ADMIN_EMAIL=admin@example.org MDHAPS_DB=sqlite \
  MDHAPS_HTTPS=1 MDHAPS_LE_EMAIL=admin@example.org \
  MDHAPS_SEARCH=1 MDHAPS_ANALYTICS=0 bash deploy/installers/install.sh
```

होस्ट से ये जाँच चलाएँ। `systemd` उपलब्ध न होने पर स्क्रिप्ट सेवाएँ शुरू किए बिना फ़ाइलें लिख सकती है। ऐसी स्थिति में इंस्टॉलेशन अधूरा मानें।

```bash
sudo nginx -t
sudo systemctl status mdhaps-api mdhaps-admin mdhaps-theme mdhaps-plugins --no-pager
sudo systemctl list-timers mdhaps-backup.timer
sudo journalctl -u mdhaps-api -u mdhaps-admin -u mdhaps-theme -n 60 --no-pager
```

## IIS और NSSM के साथ Windows Server

सोर्स फ़ोल्डर में Windows PowerShell को एडमिनिस्ट्रेटर के तौर पर खोलें। इंस्टॉलर Chocolatey, IIS URL Rewrite, ARR, NSSM और वैकल्पिक रूप से win-acme इस्तेमाल करता है। पहले Redis कनेक्शन तैयार करें। डिफ़ॉल्ट गंतव्य `C:\Sites\mdhaps` है।

```powershell
$env:MDHAPS_SOURCE_DIR = (Get-Location).Path
.\deploy\installers\install.ps1
```

स्वचालित इंस्टॉलेशन के लिए `MDHAPS_ADMIN_PASSWORD` और `MDHAPS_REDIS_URL` को अलग प्रोविज़निंग प्रक्रिया में दें। शुरू करने से पहले उदाहरण के मान बदलें। यह प्रोफ़ाइल मौजूदा Redis का इस्तेमाल करती है। Windows इंस्टॉलर ClickHouse इंस्टॉल नहीं करता।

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

सेवाओं की स्थिति, बैकअप कार्य और इंस्टॉलर के लॉग जाँचें।

```powershell
Get-Service -Name mdhaps-api,mdhaps-admin,mdhaps-theme,mdhaps-plugins
Get-ScheduledTaskInfo -TaskName 'MDHAPS backup'
Get-Content -LiteralPath 'C:\Sites\mdhaps\logs\install.log' -Tail 60
```

## इंस्टॉलर के पैरामीटर

| वेरिएबल                                                                            | अर्थ                                                                                                                                                  |
| ---------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| `MDHAPS_SITE_NAME`, `MDHAPS_DOMAIN`                                                | साइट और होस्ट के नाम, स्कीम या पथ के बिना।                                                                                                            |
| `MDHAPS_THEME` | नई Studio साइट के लिए `MDHAPS_THEME=studio` सेट करें। शुरुआती मान `default` है। उदाहरणों के लिए डेटाबेस और कॉन्फ़िगरेशन फ़ोल्डर खाली होने चाहिए। अपडेट में चुनी हुई थीम बनी रहती है। इंस्टॉलर API की सक्रिय थीम जाँचता है और चालू बिल्ड का संस्करण, भाषाएँ और ब्लॉक मैनिफ़ेस्ट से मिलाता है। |
| `MDHAPS_PORT_API`, `MDHAPS_PORT_ADMIN`, `MDHAPS_PORT_THEME`, `MDHAPS_PORT_PLUGINS` | आंतरिक पोर्ट। शुरुआती डिफ़ॉल्ट मान `8020`, `3011`, `3010`, `8030` हैं। अलग-अलग उपलब्ध पोर्ट चुनें।                                                    |
| `MDHAPS_DB`                                                                        | `sqlite` या `postgresql`। PostgreSQL के लिए `MDHAPS_DB_HOST`, `MDHAPS_DB_PORT`, `MDHAPS_DB_NAME`, `MDHAPS_DB_USER`, `MDHAPS_DB_PASSWORD` भी सेट करें। |
| `MDHAPS_SEARCH`, `MDHAPS_PORT_SEARCH`                                              | स्थानीय Meilisearch इंस्टॉल करने के लिए `1` और छोड़ने के लिए `0`।                                                                                     |
| `MDHAPS_ANALYTICS`, `MDHAPS_PORT_ANALYTICS`                                        | केवल Linux पर। ClickHouse इंस्टॉल करने के लिए `1` और छोड़ने के लिए `0`।                                                                               |
| `MDHAPS_HTTPS`, `MDHAPS_LE_EMAIL`                                                  | अपने आप प्रमाणपत्र जारी कराने के लिए `1` और संपर्क का पता दें।                                                                                        |
| `MDHAPS_OFFSITE_DIR`, `MDHAPS_BACKUP_KEY_FILE`                                     | बाहरी आर्काइव फ़ोल्डर और निजी कुंजी की अलग फ़ाइल। [बहाली](recovery.md) देखें।                                                                         |

Linux पर अतिरिक्त वेरिएबल प्रोविज़निंग एनवायरनमेंट से दें या उनके नाम `sudo --preserve-env` में जोड़ें। गोपनीय मान सिर्फ़ जॉब के सुरक्षित चरण से दें। CI में गोपनीय जानकारी दिखाए बिना तैयार हुई `core/api/.env` और फ़ाइल की अनुमतियाँ जाँचें। केवल सेवा के एनवायरनमेंट से दी गई सेटिंग की एक प्रति रखें।

नए सर्वर पर `MDHAPS_SEARCH=0` देने से Meilisearch स्थानीय रूप से इंस्टॉल नहीं होता और `core/api/.env` में `SEARCH_ENABLED=false` लिखा जाता है। नए स्थानीय इंस्टॉलेशन में भी खोज बंद रहती है। इस सेटिंग के न होने पर खोज चालू रहती है। बाहरी सेवा के लिए `SEARCH_ENABLED=true` सेट करें और [खोज](search.md) कॉन्फ़िगर करें। API फिर से शुरू करें और `core/api` से `python scripts/reindex_search.py` चलाएँ।

स्थानीय मशीन पर `node start.js` शुरू होते ही सक्रिय थीम पढ़ता है। Studio के लिए यह `THEME_RUNTIME_URL=http://127.0.0.1:3012/api/theme-runtime` सेट करता है और `THEME_REVALIDATE_URL` खाली करता है। Default पोर्ट `3010` पर `/api/revalidate` का उपयोग करती है। पोर्ट बदलने के लिए `THEME_PORT` सेट करें। थीम बदलने के बाद ऐप फिर से शुरू करें।

## तैयारी और निगरानी

इन कमांड में उदाहरण का ओरिजिन बदलें। सार्वजनिक जाँच साइट के नेटवर्क के बाहर से भी चलाएँ। साइन इन करने से पहले TLS प्रमाणपत्र और HTTP से रीडायरेक्ट जाँचें। प्रोडक्शन साइट पर एडमिन साइन-इन के लिए HTTPS और `ADMIN_ORIGINS` में ठीक वही ओरिजिन होना ज़रूरी है।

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

- API प्रक्रिया के लिए `/api/health/live`, सार्वजनिक सेवा की तैयारी के लिए `/api/health/ready` और डेटाबेस व सत्र भंडार के लिए `/api/health/editorial` जाँचें। Redis बंद होने पर संपादकों का काम रुक सकता है जबकि पाठकों को पेज दिखते रहते हैं।
- `/admin/login` पर साइन इन करें, एक अपलोड और अनूदित पेज जाँचें। खोज चालू है तो उसका इंडेक्स जाँचें। सुनिश्चित करें कि मौजूद न होने वाले पेज पर HTTP 404 मिले। केवल समीक्षा किए गए [प्लगइन](plugins.md) को मंज़ूरी दें और सिंक करें।
- कतारों और डेटाबेस की स्थिति के लिए `/api/health/operations` इस्तेमाल करें। निगरानी कुंजी को केवल `operations:read` दें। मॉनिटर का कॉन्फ़िगरेशन साइट से बाहर रखें और केवल निगरानी खाते को पहुँच दें। अलर्ट की डिलीवरी जाँचने के लिए `test-alert` और तय समय पर `check` चलाएँ। `accept` मोड सार्वजनिक परीक्षण सामग्री बनाता और हटाता है, इसलिए अलग स्टेजिंग साइट इस्तेमाल करें। खोज की जाँच तभी होती है जब वह चालू हो।

Linux के लिए मॉनिटर फ़ाइल का उदाहरण। Windows पर पूर्ण पथों की जगह `C:/Sites/mdhaps` जैसे स्थानीय पथ दें। पहले बाहरी बैकअप का मार्कर तैयार करें। सभी प्लेसहोल्डर बदलें और अलर्ट के लिए वास्तविक प्राप्तकर्ता चुनें।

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

## चलते हुए सर्वर को अपडेट करना

1. डिस्क की खाली जगह, टूल के संस्करण और बहाली के लिए उपलब्ध अंतिम आर्काइव जाँचें। मौजूदा कमिट या रिलीज़ फ़ोल्डर दर्ज करें। डेटा लिखना रोकें और चल रहे बैकअप के पूरा होने तक प्रतीक्षा करें। पहले स्टेजिंग कॉपी पर परीक्षण करें। साइट की एक प्रति पर देखें कि माइग्रेशन `032` में कितना समय लगता है। अपडेट के दौरान डेटा लिखना रोकें और बैकअप व टैग इंडेक्स के लिए डिस्क पर पर्याप्त जगह रखें।
2. नई रिलीज़ अलग फ़ोल्डर में निकालें और इंस्टॉल की गई साइट से अपडेटर चलाएँ। `MDHAPS_SOURCE_DIR` को नए सोर्स वाले फ़ोल्डर पर सेट करें। डिफ़ॉल्ट अपडेट `before-update` आर्काइव बनाता है। स्क्रिप्ट सेवाएँ रोक सकती हैं, डेटाबेस माइग्रेट कर सकती हैं, एप्लिकेशन दोबारा बिल्ड कर सकती हैं और खोज इंडेक्स अपडेट कर सकती हैं।
3. तैयारी की जाँच दोहराएँ और वास्तव में साइन इन करें। सुनिश्चित करें कि तय बैकअप और निगरानी फिर शुरू हो गए हैं। अपडेट विफल होने पर ट्रैफ़िक रोककर रखें और [बहाली](recovery.md) की प्रक्रिया अपनाएँ।

```bash
sudo MDHAPS_SOURCE_DIR=/srv/releases/mdhaps-2.0.0-rc.1 bash /var/www/mdhaps/deploy/installers/update.sh
```

```powershell
$env:MDHAPS_SOURCE_DIR = 'C:\Releases\mdhaps-2.0.0-rc.1'
& 'C:\Sites\mdhaps\deploy\installers\update.ps1'
```

अगर इंस्टॉलेशन सीधे Git का अनुसरण करता है तो `MDHAPS_SOURCE_DIR` हटाएँ और उसी अपडेटर में Linux पर `--ref` या Windows पर `-Ref` के बाद समीक्षा किया गया टैग या कमिट दें। नया पथ न मिलने पर स्थानीय कॉपी सहेजा हुआ सोर्स पथ इस्तेमाल करती है। अपडेट की जाँच का सार्वजनिक URL बदलने के लिए `MDHAPS_SITE_URL` सेट करें।

अलग API के लिए प्रोजेक्ट की मूल डायरेक्टरी से इमेज बनाएँ। उदाहरण में Python 3.12 है। डेटा, कॉन्फ़िगरेशन, अपलोड और बैकअप के लिए स्थायी वॉल्यूम लगाएँ। कनेक्शन सेटिंग और दोनों गुप्त कुंजियाँ परिवेश चर से दें। Linux सेवा का उदाहरण `ENVIRONMENT=production` के साथ `core/api/start.sh` चलाता है। पुनः आरंभ के बाद `GET /api/health/ready` जाँचें। डेटाबेस उपलब्ध न होने पर HTTP 503 मिलना चाहिए।

```sh
docker build -t mdhaps-api:2.0.0-rc.1 -f core/api/Dockerfile .
```

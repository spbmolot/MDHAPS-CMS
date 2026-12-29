# प्लगइन विकसित और तैनात करना

## दो उदाहरणों से शुरुआत करें

अलग `core/plugin-host` प्रक्रिया JavaScript और Python मॉड्यूल लोड करती है और API के अनुरोध संभालती है। मॉड्यूल सेवा खाते के अधिकारों से चलते हैं। सेवा शुरू करने से पहले स्रोत और निर्भरताएँ जाँचें। मानक `post` सामग्री प्रकार वाली परीक्षण साइट लें।

1. रिपॉज़िटरी की मूल डायरेक्टरी में निर्भरताएँ स्थापित करें और Python वातावरण सक्रिय करें। निजी टर्मिनल में प्रयोग के लिए यादृच्छिक `PLUGIN_HOST_SECRET` बनाएँ। उदाहरण नीचे है। दोनों प्रक्रियाओं को उनके परिवेश से यह मान दें। इसे कमिट या लॉग में न रखें।

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

2. API के परिवेश में `PLUGIN_HOST_URL=http://127.0.0.1:8030` सेट करें। दोनों मान भरने के बाद API फिर शुरू करें। बिना प्लगइन वाली साइट पर दोनों चर खाली रखें। [कॉन्फ़िगरेशन](configuration.md) देखें।
3. दोनों समीक्षित उदाहरणों के लिए नई डायरेक्टरी लें। टर्मिनल में `PLUGIN_HOST_SECRET` सेट करके मूल डायरेक्टरी से ये PowerShell कमांड चलाएँ। अगली बार भी अप्रयुक्त डायरेक्टरी चुनें।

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

4. दूसरे टर्मिनल में `GET http://127.0.0.1:8030/health` जाँचें। प्रशासक के रूप में प्लगइन खोलें, सर्वर से सिंक चुनें और `seo` व `reading-time` सक्षम करें। क्षमताएँ ताज़ा करने के लिए एडमिन पैनल दोबारा लोड करें। प्लगइन फ़ाइलें बदलने पर हर बार सेवा फिर शुरू करके सिंक करें।

## परिणाम जाँचें

- शीर्षक और `body` में एक अनुच्छेद लिखकर ड्राफ़्ट सहेजें। `meta_title` और `meta_description` खाली रखें। SEO प्लगइन खाली फ़ील्ड भरता है और हाथ से भरा पाठ बचाता है। `siteUrl` सेट करके CMS API से `GET /api/ext/seo/sitemap.xml` माँगें। सुनिश्चित करें कि कोई ड्राफ़्ट पता न दिखे।
- Python उदाहरण `meta.reading_minutes` लिखता है। `maxWords` को छोटा धनात्मक मान दें और लंबी पोस्ट सहेजें। सत्यापन त्रुटि आनी चाहिए और पुराना संस्करण अपरिवर्तित रहना चाहिए। सीमा वापस शून्य करें।
- अनुमान एंडपॉइंट के लिए संपादक सत्र चाहिए। Bash में `MDHAPS_TOKEN` को [API मार्गदर्शिका](api.md) के अनुसार मिले उपयोगकर्ता ऐक्सेस टोकन पर सेट करें। डिफ़ॉल्ट गति में परिणाम तीन शब्द और एक मिनट है।

```bash
curl -fsS http://127.0.0.1:8020/api/ext/reading-time/estimate \
  -H "Authorization: Bearer $MDHAPS_TOKEN" \
  -H "Content-Type: application/json" -d '{"text":"One two three"}'
```

## उदाहरणों की सूची

`examples/plugins` निर्देशिका में नीचे की तालिका के जाँचे हुए उदाहरण हैं। हर फ़ोल्डर में `README.md` है, जिसमें इंस्टॉलेशन के चरण, सेटिंग और सीमाएँ दी गई हैं। ज़रूरी फ़ोल्डर `PLUGINS_DIR` में कॉपी करें, फिर ऊपर बताए अनुसार सेवा फिर से शुरू करें, सिंक करें और प्लगइन चालू करें। एडिटर और मीडिया लाइब्रेरी के बटन एडमिन पैनल दोबारा लोड करने के बाद दिखते हैं और इनके लिए संपादक के अधिकार चाहिए। Python के उदाहरण `PLUGIN_PYTHON` में दिए इंटरप्रेटर से चलते हैं।

| प्लगइन              | रनटाइम     | कहाँ काम करता है                                  | क्या करता है                                                                                                                               |
| ------------------- | ---------- | ------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| `ai-assistant`      | JavaScript | सामग्री एडिटर, अनुवाद एडिटर, मीडिया लाइब्रेरी     | Ollama या OpenAI-संगत API के ज़रिए अनुवाद, नया पाठ, SEO और Open Graph पाठ और छवियों के विवरण सुझाता है। नतीजे को व्यक्ति जाँचकर सहेजता है। |
| `atom`              | JavaScript | `GET /api/ext/atom/feed.xml`                      | 20 सबसे नई प्रकाशित पोस्ट वाला Atom 1.0 फ़ीड देता है।                                                                                      |
| `brand-dictionary`  | JavaScript | सामग्री एडिटर                                     | ड्राफ़्ट बदले बिना पाठ को ब्रांड के पसंदीदा शब्दों से मिलाकर जाँचता है।                                                                    |
| `image-palette`     | JavaScript | मीडिया लाइब्रेरी                                  | छवि के दो सबसे ज़्यादा आने वाले रंग खोजता है और उन्हें HEX कोड के रूप में कॉपी करता है।                                                    |
| `indexnow`          | JavaScript | प्रकाशन, अपडेट और प्रकाशन हटाने के बाद            | बदली हुई पोस्ट का पता IndexNow के ज़रिए सर्च इंजनों को बताता है।                                                                           |
| `json-feed`         | JavaScript | `GET /api/ext/json-feed/feed.json`                | 20 सबसे नई प्रकाशित पोस्ट वाला JSON Feed 1.1 फ़ीड देता है।                                                                                 |
| `json-ld`           | JavaScript | `GET /api/ext/json-ld/post/:slug`                 | एक प्रकाशित पोस्ट के लिए JSON-LD में schema.org Article मार्कअप देता है: शीर्षक, तारीखें, लेखक और छवि।                                     |
| `markdown-export`   | Python     | सामग्री एडिटर                                     | बदलाव सहेजे बिना मौजूदा लेख को Markdown में डाउनलोड करता है।                                                                               |
| `photo-redaction`   | JavaScript | मीडिया लाइब्रेरी                                  | नई PNG प्रति पर चुने हुए हिस्सों को अपारदर्शी काले आयतों से ढकता है।                                                                       |
| `photo-studio`      | JavaScript | मीडिया लाइब्रेरी                                  | मीडिया लाइब्रेरी में 16:9 कवर, चौकोर थंबनेल और WebP प्रति बनाता है।                                                                        |
| `reading-time`      | Python     | सहेजते समय, `POST /api/ext/reading-time/estimate` | पोस्ट के लिए `meta.reading_minutes` लिखता है और शब्दों की सीमा लागू कर सकता है।                                                            |
| `rss`               | JavaScript | `GET /api/ext/rss/feed.xml`                       | 20 सबसे नई प्रकाशित पोस्ट वाला RSS 2.0 फ़ीड देता है।                                                                                       |
| `seo`               | JavaScript | सहेजते समय, `GET /api/ext/seo/sitemap.xml`        | पोस्ट के खाली `meta_title` और `meta_description` फ़ील्ड भरता है और साइटमैप देता है।                                                        |
| `text-stats`        | JavaScript | सामग्री एडिटर                                     | ड्राफ़्ट बदले बिना हर टेक्स्ट फ़ील्ड के शब्द या वर्ण गिनता है।                                                                             |
| `translation-check` | Python     | अनुवाद एडिटर                                      | हर अनूदित फ़ील्ड में छूटी हुई संख्याएँ और प्लेसहोल्डर खोजता है।                                                                            |
| `typographer`       | Python     | सामग्री एडिटर                                     | मूल पाठ बदले बिना रूसी उद्धरण चिह्नों और डैश का पूर्वावलोकन दिखाता है।                                                                     |
| `utm-builder`       | JavaScript | सामग्री एडिटर                                     | ड्राफ़्ट बदले बिना UTM टैग वाले अभियान लिंक बनाता है।                                                                                      |
| `watermark`         | JavaScript | मीडिया लाइब्रेरी                                  | मीडिया लाइब्रेरी में हस्ताक्षरित WebP प्रति सहेजता है और मूल फ़ाइल नहीं बदलता।                                                             |

## प्लगइन लिखें

JavaScript का शुरुआती ढाँचा बनाने के लिए संवादात्मक जनरेटर चलाएँ। यह मौजूदा कार्य डायरेक्टरी में नई डायरेक्टरी बनाता है। समीक्षा के बाद इसे `PLUGINS_DIR` में कॉपी करें। प्रकार `packages/plugin-api` में और कार्यान्वयन `examples/plugins/seo` में देखें।

```bash
pnpm --filter create-cms-plugin build
node packages/create-cms-plugin/dist/index.js
```

Python के लिए `title-check` नाम का फ़ोल्डर बनाकर ये दो फ़ाइलें डालें। नाम `slug` से मेल खाना चाहिए। प्लगइन की निर्भरताएँ पहले से स्थापित होने वाला इंटरप्रेटर चुनें।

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

दो अक्षर का शीर्षक और एक लंबा शीर्षक जाँचें। पहला सहेजना `422` के साथ विफल होना चाहिए। सहेजने से पहले का हुक `fields` और `meta` के बदले नए मान लौटा सकता है। असंबंधित मान बनाए रखें। `slug` और `status` API के नियंत्रण में हैं। हुक सहेजने के ट्रांज़ैक्शन में चलता है इसलिए इसे छोटा रखें। कमिट के बाद स्वतंत्र एकीकरण के लिए [वेबहुक](api.md) लें।

## पैकेज बनाएँ और संस्करण स्वीकृत करें

1. पैकेज बनाने से पहले स्रोत जाँचें। सत्यापन मॉड्यूल चलाता है। उपकरण डिफ़ॉल्ट रूप से `examples/plugins` लेता है। दूसरी मूल डायरेक्टरी `--source` से दें। अतिरिक्त स्क्रिप्ट और डेटा `releaseFiles` में स्पष्ट लिखें। प्रमाण आर्काइव से बाहर रखें।

```bash
python core/plugin-host/package_plugin.py plugin-reading-time-v1.0.0
python core/plugin-host/test_package.py
```

2. हस्ताक्षरित GitHub रिलीज़ खोलने से पहले चेकसम, जारीकर्ता और वर्कफ़्लो पहचान जाँचें। भरोसेमंद रिपॉज़िटरी और संस्करण भरें। तीन डाउनलोड की गई फ़ाइलों वाली डायरेक्टरी में चलाएँ।

```bash
repo=spbmolot/MDHAPS-CMS
tag=plugin-reading-time-v1.0.0
sha256sum -c "$tag.zip.sha256"
cosign verify-blob --bundle "$tag.zip.bundle" \
  --certificate-identity "https://github.com/$repo/.github/workflows/plugin-release.yml@refs/tags/$tag" \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com "$tag.zip"
```

3. सेवा रोककर सत्यापित फ़ोल्डर कॉपी करें। `NODE_ENV=production` में `PLUGINS_DIR/approved.json` के अंदर स्वीकृत संस्करण ठीक-ठीक लिखें। केवल समीक्षित प्लगइन रखें। खाली ऐरे सभी प्लगइन बंद करता है। सूची पहचान और संस्करण जाँचती है इसलिए लिखने का अधिकार तैनाती खाते तक सीमित रखें।

```json
[{ "slug": "reading-time", "version": "1.0.0" }]
```

4. फिर शुरू करें, सिंक करें, सक्षम करें और प्रकाशन से पहले ड्राफ़्ट जाँचें। तय अनिवार्य जाँच न चल सके तो सहेजने पर `503` मिल सकता है। सेवा लॉग, स्वीकृत संस्करण, साझा गुप्त मान और इंटरप्रेटर जाँचें। वापस लौटने के लिए पिछली प्लगइन डायरेक्टरी और स्वीकृतियाँ साथ बहाल करें, फिर शुरू करके दोबारा सिंक करें।

## थीम और एक्सटेंशन की संगतता

तैनाती से पहले पूरा मैनिफ़ेस्ट `POST /api/themes/check-compatibility` या `POST /api/plugins/check-compatibility` पर भेजें। उत्तर में संस्करण और क्षमताएँ मिलती हैं। `409 extension_incompatible` मिलने पर आवश्यकताएँ सुधारें या संगत बिल्ड लें। नीचे थीम और प्लगइन के उदाहरण हैं।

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

स्थिर संस्करण `x.y.z` लिखें। मान्य ऑपरेटर `=`, `>`, `>=`, `<`, `<=`, `^` और `~` हैं। स्पेस से अलग सभी शर्तें पूरी होनी चाहिए। अपने प्रकार की सूची से केवल ज़रूरी क्षमताएँ घोषित करें।

```text
theme   content i18n pageBlocks forms previewRoutes menus
plugin  hooks routes adminActions contentTypes fields python settings
```

पुराने मैनिफ़ेस्ट बिना `requires` के और पुरानी कुंजियाँ `mdhapsVersion` और `requires.mdhaps` अभी भी मान्य हैं। अपडेट करते समय सीमा को `requires.cms` में ले जाएँ, जाँची गई संस्करण सीमाएँ जोड़ें, प्लगइन का संस्करण बढ़ाएँ और `approved.json` अपडेट करें। पहले परीक्षण साइट पर समन्वयन और ड्राफ़्ट सहेजने की जाँच करें।

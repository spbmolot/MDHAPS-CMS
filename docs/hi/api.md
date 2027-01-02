# API और एकीकरण

## पहला पृष्ठ पढ़ें

API चलाएँ और एडमिन पैनल में पोस्ट प्रकाशित करें। टर्मिनल के उदाहरण Bash, curl और स्थानीय विकास पोर्ट पर आधारित हैं। तैनात साइट पर सार्वजनिक HTTPS ओरिजिन लें। विधियाँ, पथ और क्वेरी पैरामीटर [HTTP संदर्भ](routes.md) में देखें। विकास के दौरान अनुरोध और उत्तर मॉडल देखने के लिए `/docs` खोलें।

```bash
API=http://127.0.0.1:8020/api
curl -fsS "$API/health/ready"
curl -fsS "$API/content/post?page=1&limit=10"
```

`items` पढ़ें और `page` को `pages` तक बढ़ाएँ। आइटम के `slug` से `GET /api/content/{content_type}/{slug}` चलाएँ। सामग्री प्रकार से `fields` की संरचना तय होती है। सार्वजनिक पठन में प्रकाशित सामग्री मिलती है। खाली सूची का अर्थ केवल ड्राफ़्ट मौजूद होना भी हो सकता है। भाषा सक्षम करके स्थानीय सूची के लिए `locale=ru` भेजें।

`GET /api/content/{content_type}/{slug}` के उत्तर में `published_locales` उन सक्रिय भाषाओं की सूची देता है जिनके अनुवाद प्रकाशित हैं। ड्राफ़्ट के पूर्वावलोकन के लिए इस फ़ील्ड पर निर्भर न रहें। `hreflang` में मुख्य भाषा जोड़ें और हर पेज की उपलब्धता जाँचें।

`post` और `page` के लिए सामग्री के पते के अंत में `?include_translation=ru` जोड़ें। इससे मूल सामग्री और एक अनुवाद एक ही अनुरोध में मिलते हैं। `published_translation` में केवल सक्रिय भाषा के प्रकाशित अनुवाद के `fields` और `meta` होते हैं। मूल फ़ील्ड नहीं बदलते। अगर अनुवाद मौजूद नहीं है, प्रकाशित नहीं हुआ है या अनुरोध में `draft_token` का इस्तेमाल हुआ है, तो यह ऑब्जेक्ट नहीं मिलता।

## प्रमाण चुनें

- सेवा के लिए `api_keys:manage` वाला प्रशासक सेटिंग → API कुंजियाँ में कुंजी बनाए। गुप्त मान एक बार कॉपी करके सर्वर के सुरक्षित भंडार में रखें, समाप्ति तय करें और आवश्यक [अनुमतियाँ](roles.md) ही दें। `X-API-Key` या `Authorization: Bearer` भेजें। मशीन कुंजी से उपयोगकर्ता प्रबंधन या नई कुंजियाँ जारी करना संभव नहीं है।
- उपयोगकर्ता एकीकरण में ईमेल और पासवर्ड HTTPS पर JSON के रूप में `POST /api/auth/login` को भेजें। ऐक्सेस टोकन Bearer के रूप में दें। अवधि बीतने पर `POST /api/auth/refresh` के साथ `refresh_token` एक बार इस्तेमाल करें, दोनों टोकन साथ बदलें और समवर्ती रिफ़्रेश क्रम से चलाएँ। `POST /api/auth/logout` से सत्र समाप्त करें।
- एडमिन पैनल `apiFetch` (फ़ाइल `core/admin/lib/api.ts` में), सत्र कुकी, Redis और `X-MDHAPS-Session` इस्तेमाल करता है। [कॉन्फ़िगरेशन](configuration.md) के अनुसार `ADMIN_ORIGINS` सेट करें। सेवा कुंजियाँ ब्राउज़र कोड या सार्वजनिक परिवेश चरों में कभी न डालें।

## प्रोफ़ाइल की प्राथमिकताएँ सहेजें

`GET /api/auth/session/appearance` से `profile_key` और मौजूदा प्राथमिकताएँ पढ़ें। `PATCH /api/auth/session/appearance` के लिए यह कुंजी, मान्य ब्राउज़र सत्र, अनुमत स्रोत और `X-MDHAPS-Session: 1` हेडर अब भी ज़रूरी हैं। खाता बदल जाने पर API `409` लौटाता है।

सामान्य अनुरोध का प्रारूप पहले जैसा है। सशर्त बदलाव के लिए `expected` ऑब्जेक्ट में उन सभी फ़ील्ड के पुराने मान दें जिन्हें आप बदल रहे हैं (`accent_color`, `theme`, `locale`)। कोई अतिरिक्त फ़ील्ड न जोड़ें। हर प्राथमिकता का मान `null` हो सकता है। अगर सिर्फ़ थीम को `light` से `dark` में बदल रहे हैं, तो `expected` में `{"theme":"light"}` इस्तेमाल करें।

API एक ही अविभाज्य चरण में मान जाँचता और सहेजता है। एक भी मान मेल न खाने पर API `412` लौटाता है और कोई फ़ील्ड नहीं बदलता। सशर्त दोबारा प्रयास के लिए पहले API और फिर उपयोगकर्ता इंटरफ़ेस अपडेट करें।

## संपादन मिटाए बिना ड्राफ़्ट लिखें

मानक `post` स्कीमा वाली परीक्षण साइट लें। `content:read` और `content:write` वाली कुंजी `MDHAPS_API_KEY` में रखें। अनूठा पता चुनें। बनाने का अनुरोध सिर्फ़ एक बार चलाएँ।

```bash
curl -fsS "$API/content/post" \
  -H "X-API-Key: $MDHAPS_API_KEY" -H "Content-Type: application/json" \
  -d '{"slug":"integration-demo","status":"draft","fields":{"title":"First draft","body":"<p>Hello</p>"}}'
curl -fsS "$API/content/post/integration-demo" -H "X-API-Key: $MDHAPS_API_KEY"
```

1. `version` पढ़ें। इसे `expected_version` मानकर `PUT /api/content/post/integration-demo` के JSON बॉडी में दें। नीचे उदाहरण के संस्करण की जगह पढ़ा हुआ मान रखें।

```json
{ "expected_version": 1, "fields": { "title": "Revised draft" } }
```

2. `409` पर स्थानीय संपादन बचाकर नवीनतम सामग्री लें और दोबारा भेजने से पहले टकराव सुलझाएँ। `422` पर अनिवार्य फ़ील्ड, स्कीमा की शर्तें और प्लगइन सत्यापन जाँचें। `401` या `403` पर प्रमाण की वैधता और अनुमतियाँ देखें।
3. प्रकाशन के लिए `content:publish` चाहिए। `POST /api/content/post/integration-demo/publish` के लिए क्वेरी स्ट्रिंग में `expected_version` दें। अनुमोदन ज़रूरी हो तो एडमिन पैनल की संपादकीय प्रक्रिया अपनाएँ। बिना प्रमाण भेजे सार्वजनिक परिणाम जाँचें।

## GraphQL और TypeScript

केवल पढ़ने का GraphQL स्कीमा सक्रिय सामग्री प्रकारों पर आधारित है। एक रिकॉर्ड के लिए एकवचन फ़ील्ड के साथ `slug` और संग्रह के लिए `postList` लें। HTTP 200 मिलने पर भी `errors` ऐरे देखें। लिखने के लिए REST इस्तेमाल करें। प्रोडक्शन में इंट्रोस्पेक्शन बंद है।

```bash
curl -fsS "$API/graphql" -H "Content-Type: application/json" \
  -d '{"query":"{ postList(page: 1, limit: 10, sort: \"slug\") { total pages items { slug status } } }"}'
```

`@mdhaps/sdk` इस्तेमाल करने वाले वर्कस्पेस TypeScript प्रोजेक्ट के मूल URL में `/api` शामिल है। प्रमाण अलग रखने के लिए हर उपयोगकर्ता सत्र का अलग क्लाइंट बनाएँ।

```ts
import { createClient } from '@mdhaps/sdk';

const client = createClient({ apiUrl: 'http://127.0.0.1:8020/api' });
const page = await client.getContent('post', { page: 1, limit: 10 });
console.log(page.items.map((post) => post.slug));
```

`MDHAPS_API_KEY` में `content_types:read` वाली कुंजी सेट करके मूल डायरेक्टरी से फ़ील्ड प्रकार बनाएँ। स्कीमा या प्लगइन बदलने के बाद दोबारा बनाएँ और उनका इस्तेमाल करने वाले ऐप में टाइप जाँच चलाएँ।

```bash
pnpm --filter @mdhaps/codegen build
node packages/codegen/dist/index.js --api-url "$API" --out mdhaps-types.d.ts
```

## वेबहुक जाँचें और संसाधित करें

1. HTTPS रिसीवर दर्ज करें। `GET /api/webhooks/events` से `content.published` जैसे इवेंट चुनें और सदस्यता का गुप्त मान सुरक्षित रखें। व्यावसायिक कार्रवाई सक्षम करने से पहले `POST /api/webhooks/{webhook_id}/test` चलाएँ।
2. `X-Webhook-Signature` जाँचने के लिए पार्स किए हुए JSON को Python में क्रमबद्ध कुंजियों और डिफ़ॉल्ट स्वरूप के साथ सीरियलाइज़ करें। प्रेषक इसी रूप पर हस्ताक्षर करता है। एस्केप और रिक्त स्थान समेत `core/api/app/core/webhooks.py` का कोड हूबहू अपनाएँ। हस्ताक्षर गायब या अमान्य हो तो अनुरोध अस्वीकार करें।

```python
import hashlib
import hmac
import json

def valid(body: bytes, secret: str, signature: str) -> bool:
    payload = json.dumps(json.loads(body), sort_keys=True).encode("utf-8")
    expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, expected)
```

3. सदस्यता और `X-Webhook-Event-ID` से दोहराव हटाएँ। `2xx` उत्तर देने से पहले इवेंट स्थायी रूप से सहेजें और धीमे काम असिंक्रोनस ढंग से करें। `GET /api/webhooks/{webhook_id}/deliveries` पर डिलीवरी प्रयास जाँचें। एक इवेंट दो बार आए तो भी पुनः प्रयास सुरक्षित होना चाहिए।

`blocks` फ़ील्ड के सेक्शन में `_block_id` हो सकती है। इसमें 32 हेक्साडेसिमल वर्ण होते हैं और अक्षर छोटे होते हैं। संपादन, स्थान बदलने, निर्यात और आयात के दौरान इसे बनाए रखें। जुड़े अनुवाद के लिए वही आईडी भेजें। हर नई कॉपी को अलग आईडी दें। किसी एक रिकॉर्ड या अनुवाद में आईडी दोहराई नहीं जा सकती।

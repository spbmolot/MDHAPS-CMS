import type { Dictionary } from './en';

const hi: Dictionary = {
  skipLink: 'सामग्री पर जाएँ',

  site: {
    metaDescription: 'Next.js के साथ आधुनिक हेडलेस CMS',
  },

  comments: {
    title: 'टिप्पणियाँ',
    name: 'आपका नाम',
    body: 'टिप्पणी',
    submit: 'समीक्षा के लिए भेजें',
    review: 'मंज़ूरी के बाद टिप्पणियाँ दिखाई देंगी।',
    sent: 'धन्यवाद। आपकी टिप्पणी समीक्षा के लिए भेजी गई है।',
    error: 'टिप्पणी नहीं भेजी जा सकी। फिर से कोशिश करें।',
    more: 'और टिप्पणियाँ दिखाएँ',
  },
  nav: {
    ariaMain: 'मुख्य नेविगेशन',
    blog: 'ब्लॉग',
    about: 'परिचय',
    menu: 'मेनू',
    closeMenu: 'मेनू बंद करें',
  },

  header: {
    preferencesError: 'आपकी सेटिंग सेव नहीं हो सकीं।',
    searchPlaceholder: 'खोजें…',
    searchAriaLabel: 'खोजें',
    language: 'भाषा',
  },

  themeToggle: {
    toggle: 'रंग थीम बदलें',
    toLight: 'हल्की थीम पर जाएँ',
    toDark: 'गहरी थीम पर जाएँ',
  },

  footer: {
    description:
      'एक आधुनिक हेडलेस CMS: सामग्री एडमिन पैनल में प्रबंधित होती है और यहाँ Next.js सर्वर-साइड रेंडरिंग से दिखाई जाती है।',
    navigate: 'नेविगेशन',
    ariaLabel: 'फ़ुटर',
    blog: 'ब्लॉग',
    about: 'परिचय',
    search: 'खोज',
    ariaSocial: 'सोशल मीडिया',
    social: 'सोशल मीडिया',
    copyright: '© {year} MDHAPS CMS. सर्वाधिकार सुरक्षित।',
  },

  home: {
    badge: 'आधुनिक हेडलेस CMS',
    titlePrefix: '',
    titleBrand: 'MDHAPS CMS',
    titleSuffix: ' में आपका स्वागत है',
    tagline:
      'अपनी सामग्री आसानी से बनाएँ और प्रबंधित करें — पाठकों के लिए तेज़, संपादकों के लिए सुविधाजनक',
    viewBlog: 'ब्लॉग देखें',
    adminPanel: 'एडमिन पैनल',
    latestPosts: 'नवीनतम पोस्ट',
    latestPostsSub: 'ब्लॉग से ताज़ा लेख',
    viewAllPosts: 'सभी पोस्ट देखें',
    featuresTitle: 'विशेषताएँ',
    featuresSub: 'एक आधुनिक CMS से आप जो अपेक्षा करते हैं, सब कुछ',
    features: [
      {
        title: 'तेज़',
        text: 'Next.js App Router के साथ सर्वर-साइड रेंडरिंग, बेहतरीन प्रदर्शन के लिए',
      },
      {
        title: 'विस्तारयोग्य',
        text: 'कस्टम कार्यक्षमता जोड़ने के लिए प्लगइन सिस्टम',
      },
      {
        title: 'थीम योग्य',
        text: 'कस्टम थीम बनाएँ या डिफ़ॉल्ट थीम का उपयोग करें',
      },
    ],
  },

  blog: {
    title: 'ब्लॉग',
    subtitle: 'नवीनतम लेख और अपडेट',
    metaTitle: 'ब्लॉग',
    metaDescription: 'नवीनतम लेख और अपडेट',
    postsTagged: 'टैग किए गए पोस्ट',
    clear: 'हटाएँ',
    clearTagAria: 'टैग फ़िल्टर हटाएँ',
    errorTitle: 'सामग्री अस्थायी रूप से उपलब्ध नहीं है',
    errorText: 'कृपया थोड़ी देर में फिर प्रयास करें।',
    tryAgain: 'फिर प्रयास करें',
    goHome: 'होम पर जाएँ',
    emptyTagTitle: 'अभी “{tag}” टैग वाली कोई पोस्ट नहीं है',
    emptyTagText: 'कोई दूसरा टैग आज़माएँ या सभी पोस्ट ब्राउज़ करें।',
    viewAllPosts: 'सभी पोस्ट देखें',
    emptyTitle: 'अभी कोई पोस्ट नहीं',
    emptyText:
      'ब्लॉग अभी खाली है। एडमिन पैनल में अपनी पहली पोस्ट प्रकाशित करें, वह यहाँ दिखाई देगी।',
    goToAdmin: 'एडमिन पैनल पर जाएँ',
  },

  pagination: {
    ariaLabel: 'पेजिनेशन',
    pageOf: 'पेज {page} / {pages}',
    previous: 'पिछला',
    next: 'अगला',
    prevAria: 'पिछले पेज पर जाएँ',
    nextAria: 'अगले पेज पर जाएँ',
    pageAria: 'पेज {page}',
    pageCurrentAria: 'पेज {page}, वर्तमान पेज',
  },

  post: {
    backToBlog: 'ब्लॉग पर वापस जाएँ',
    minRead: '{minutes} मिनट में पढ़ें',
    previousPost: 'पिछली पोस्ट',
    nextPost: 'अगली पोस्ट',
    morePosts: 'और पोस्ट',
    relatedPosts: 'संबंधित पोस्ट',
  },

  postCard: {
    anonymous: 'अनाम',
    noExcerpt: 'कोई सारांश उपलब्ध नहीं',
    draft: 'ड्राफ़्ट',
  },

  preview: {
    unsupported: 'थीम यह ब्लॉक नहीं दिखा सकती',
    badge: 'पूर्वावलोकन',
    title: 'सामग्री पूर्वावलोकन',
    notice:
      'आप अंतिम सहेजा गया संस्करण देख रहे हैं। यह पेज इंडेक्स नहीं होता और केवल पूर्वावलोकन लिंक से दिखाई देता है।',
  },

  search: {
    metaTitle: 'खोज',
    title: 'खोज',
    subtitle: 'शीर्षक या सामग्री से पोस्ट खोजें',
    placeholder: 'पोस्ट खोजें…',
    inputAriaLabel: 'पोस्ट खोजें',
    button: 'खोजें',
    unavailable: 'खोज अभी उपलब्ध नहीं है। कृपया बाद में फिर प्रयास करें।',
    failed: 'खोज विफल रही। कृपया बाद में फिर प्रयास करें।',
    persistPre: 'यदि समस्या बनी रहती है, तो इसके बजाय ',
    persistLink: 'ब्लॉग',
    persistPost: ' ब्राउज़ करें।',
    hint: 'ऊपर कुछ शब्द लिखें और Enter दबाएँ — पोस्ट शीर्षक, सारांश और सामग्री से मेल खाती हैं।',
    recentPosts: 'हाल की पोस्ट',
    nothingFound: '“{query}” के लिए कुछ नहीं मिला',
    found: 'मिले: {total}',
    noMatchTitle: 'इस खोज से कोई पोस्ट मेल नहीं खाती। आज़माएँ:',
    tipShorter: 'छोटे या अधिक सामान्य शब्द',
    tipSpelling: 'वर्तनी जाँचना',
    tipSynonyms: 'समानार्थी शब्द — खोज पूरे शब्दों से मेल खाती है',
  },

  about: {
    metaTitle: 'परिचय',
    metaDescription: 'इस साइट और MDHAPS CMS के बारे में, जिस पर यह चलती है',
    title: 'परिचय',
    subtitle: 'इस साइट के बारे में कुछ शब्द',
    introPre: 'यह साइट ',
    introBrand: 'MDHAPS CMS',
    introPost:
      ' पर चलती है — एक आधुनिक हेडलेस कंटेंट मैनेजमेंट सिस्टम। सामग्री एडमिन पैनल के माध्यम से प्रबंधित होती है और तेज़ पेज लोड और अच्छे SEO के लिए Next.js सर्वर-साइड रेंडरिंग से यहाँ दिखाई जाती है।',
    findTitle: 'यहाँ आप क्या पा सकते हैं',
    findPre: '',
    findLink: 'ब्लॉग',
    findPost:
      ' में नवीनतम लेख और अपडेट संग्रहित हैं। शीर्षक या सामग्री से पोस्ट जल्दी खोजने के लिए हेडर की खोज का उपयोग करें।',
    techTitle: 'तकनीक',
    tech1: 'कंटेंट टाइप, मीडिया और प्रकाशन वर्कफ़्लो के साथ हेडलेस API',
    tech2: 'इंक्रीमेंटल स्टैटिक रीजेनरेशन के साथ सर्वर-रेंडर्ड थीम',
    tech3: 'फ़ुल-टेक्स्ट खोज और प्लग करने योग्य एक्सटेंशन',
    outroPre: 'इस पेज को अपनी कहानी से बदलें: अपनी थीम में',
    outroFile: ' app/about/page.tsx ',
    outroPost: 'संपादित करें, या एडमिन पैनल से सामग्री प्रबंधित करें।',
  },

  notFound: {
    title: 'पेज नहीं मिला',
    text: 'आप जो पेज खोज रहे हैं वह मौजूद नहीं है या उसे हटा दिया गया है।',
    backHome: 'होम पर वापस जाएँ',
  },

  error: {
    title: 'कुछ गलत हो गया',
    text: 'पेज लोड नहीं हो सका। यह अक्सर अस्थायी होता है — सर्वर तक पहुँचने में छोटी-सी रुकावट — इसलिए फिर कोशिश करने से आमतौर पर काम बन जाता है।',
    reference: 'त्रुटि संदर्भ:',
    tryAgain: 'फिर प्रयास करें',
    goHome: 'होम पर जाएँ',
  },
};

export default hi;

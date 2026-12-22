import type { Dictionary } from './en';

const ar: Dictionary = {
  skipLink: 'تخطَّ إلى المحتوى',

  site: {
    metaDescription: 'نظام إدارة محتوى headless حديث مع Next.js',
  },

  comments: {
    title: 'التعليقات',
    name: 'اسمك',
    body: 'تعليق',
    submit: 'إرسال للمراجعة',
    review: 'تظهر التعليقات بعد الموافقة عليها.',
    sent: 'شكرًا. تعليقك بانتظار المراجعة.',
    error: 'تعذر الإرسال. حاول مرة أخرى.',
    more: 'عرض المزيد من التعليقات',
  },
  nav: {
    ariaMain: 'التنقل الرئيسي',
    blog: 'المدونة',
    about: 'حول',
    menu: 'القائمة',
    closeMenu: 'إغلاق القائمة',
  },

  header: {
    preferencesError: 'تعذّر حفظ تفضيلاتك.',
    searchPlaceholder: 'بحث…',
    searchAriaLabel: 'بحث',
    language: 'اللغة',
  },

  themeToggle: {
    toggle: 'تبديل سمة الألوان',
    toLight: 'التبديل إلى السمة الفاتحة',
    toDark: 'التبديل إلى السمة الداكنة',
  },

  footer: {
    description:
      'نظام إدارة محتوى headless حديث: يُدار المحتوى من لوحة الإدارة ويُعرض هنا باستخدام العرض من جانب الخادم في Next.js.',
    navigate: 'التنقل',
    ariaLabel: 'التذييل',
    blog: 'المدونة',
    about: 'حول',
    search: 'بحث',
    ariaSocial: 'وسائل التواصل الاجتماعي',
    social: 'وسائل التواصل',
    copyright: '© {year} MDHAPS CMS. جميع الحقوق محفوظة.',
  },

  home: {
    badge: 'نظام إدارة محتوى headless حديث',
    titlePrefix: 'مرحباً بك في ',
    titleBrand: 'MDHAPS CMS',
    titleSuffix: '',
    tagline: 'أنشئ محتواك وأدره بسهولة — سريع للقرّاء، ومريح للمحررين',
    viewBlog: 'عرض المدونة',
    adminPanel: 'لوحة الإدارة',
    latestPosts: 'أحدث المقالات',
    latestPostsSub: 'مقالات جديدة من المدونة',
    viewAllPosts: 'عرض جميع المقالات',
    featuresTitle: 'المميزات',
    featuresSub: 'كل ما تتوقعه من نظام إدارة محتوى حديث',
    features: [
      {
        title: 'سريع',
        text: 'عرض من جانب الخادم باستخدام Next.js App Router لأداء مثالي',
      },
      {
        title: 'قابل للتوسيع',
        text: 'نظام إضافات لإضافة وظائف مخصصة',
      },
      {
        title: 'قابل للتخصيص',
        text: 'أنشئ سمات مخصصة أو استخدم السمة الافتراضية',
      },
    ],
  },

  blog: {
    title: 'المدونة',
    subtitle: 'أحدث المقالات والمستجدات',
    metaTitle: 'المدونة',
    metaDescription: 'أحدث المقالات والمستجدات',
    postsTagged: 'مقالات موسومة بـ',
    clear: 'مسح',
    clearTagAria: 'مسح تصفية الوسم',
    errorTitle: 'المحتوى غير متاح مؤقتاً',
    errorText: 'يرجى المحاولة مرة أخرى بعد قليل.',
    tryAgain: 'حاول مرة أخرى',
    goHome: 'العودة إلى الرئيسية',
    emptyTagTitle: 'لا توجد مقالات موسومة بـ «{tag}» بعد',
    emptyTagText: 'جرّب وسمًا آخر أو تصفح جميع المقالات.',
    viewAllPosts: 'عرض جميع المقالات',
    emptyTitle: 'لا توجد مقالات بعد',
    emptyText: 'المدونة فارغة حالياً. انشر مقالك الأول من لوحة الإدارة وسيظهر هنا.',
    goToAdmin: 'الانتقال إلى لوحة الإدارة',
  },

  pagination: {
    ariaLabel: 'ترقيم الصفحات',
    pageOf: 'الصفحة {page} من {pages}',
    previous: 'السابق',
    next: 'التالي',
    prevAria: 'الانتقال إلى الصفحة السابقة',
    nextAria: 'الانتقال إلى الصفحة التالية',
    pageAria: 'الصفحة {page}',
    pageCurrentAria: 'الصفحة {page}، الصفحة الحالية',
  },

  post: {
    backToBlog: 'العودة إلى المدونة',
    minRead: 'مدة القراءة: {minutes} دقائق',
    previousPost: 'المقال السابق',
    nextPost: 'المقال التالي',
    morePosts: 'مقالات أخرى',
    relatedPosts: 'مقالات ذات صلة',
  },

  postCard: {
    anonymous: 'مجهول',
    noExcerpt: 'لا يوجد مقتطف متاح',
    draft: 'مسودة',
  },

  preview: {
    unsupported: 'لا يدعم هذا القالب عرض هذه الكتلة',
    badge: 'معاينة',
    title: 'معاينة المحتوى',
    notice: 'أنت تشاهد أحدث نسخة محفوظة. هذه الصفحة لا تُفهرس ولا تظهر إلا عبر رابط المعاينة.',
  },

  search: {
    metaTitle: 'بحث',
    title: 'بحث',
    subtitle: 'اعثر على المقالات بالعنوان أو المحتوى',
    placeholder: 'ابحث في المقالات…',
    inputAriaLabel: 'ابحث في المقالات',
    button: 'بحث',
    unavailable: 'البحث غير متاح حالياً. يرجى المحاولة لاحقاً.',
    failed: 'فشل البحث. يرجى المحاولة لاحقاً.',
    persistPre: 'إذا استمرت المشكلة، تصفح ',
    persistLink: 'المدونة',
    persistPost: ' بدلاً من ذلك.',
    hint: 'اكتب بعض الكلمات أعلاه واضغط Enter — تُطابق المقالات بالعنوان والمقتطف والمحتوى.',
    recentPosts: 'أحدث المقالات',
    nothingFound: 'لم يتم العثور على شيء لـ «{query}»',
    found: 'النتائج: {total}',
    noMatchTitle: 'لا توجد مقالات تطابق هذا البحث. جرّب:',
    tipShorter: 'كلمات أقصر أو أكثر عمومية',
    tipSpelling: 'التحقق من الإملاء',
    tipSynonyms: 'المرادفات — البحث يطابق الكلمات الكاملة',
  },

  about: {
    metaTitle: 'حول',
    metaDescription: 'حول هذا الموقع ونظام MDHAPS CMS الذي يعمل عليه',
    title: 'حول',
    subtitle: 'بضع كلمات عن هذا الموقع',
    introPre: 'هذا الموقع يعمل بنظام ',
    introBrand: 'MDHAPS CMS',
    introPost:
      ' — نظام إدارة محتوى headless حديث. يُدار المحتوى عبر لوحة الإدارة ويُعرض هنا باستخدام العرض من جانب الخادم في Next.js لتحميل سريع للصفحات وتحسين جيد لمحركات البحث.',
    findTitle: 'ما الذي يمكنك إيجاده هنا',
    findPre: '',
    findLink: 'المدونة',
    findPost:
      ' تجمع أحدث المقالات والمستجدات. استخدم البحث في الترويسة للعثور بسرعة على المقالات بالعنوان أو المحتوى.',
    techTitle: 'التقنية',
    tech1: 'واجهة برمجة تطبيقات headless مع أنواع محتوى ووسائط وسير عمل النشر',
    tech2: 'سمة معروضة من الخادم مع إعادة توليد ثابتة تزايدية',
    tech3: 'بحث نصي كامل وإضافات قابلة للتوصيل',
    outroPre: 'استبدل هذه الصفحة بقصتك الخاصة: عدّل',
    outroFile: ' app/about/page.tsx ',
    outroPost: 'في سمتك، أو أدر المحتوى عبر لوحة الإدارة.',
  },

  notFound: {
    title: 'الصفحة غير موجودة',
    text: 'الصفحة التي تبحث عنها غير موجودة أو تم نقلها.',
    backHome: 'العودة إلى الرئيسية',
  },

  error: {
    title: 'حدث خطأ ما',
    text: 'تعذر تحميل الصفحة. غالباً ما يكون هذا مؤقتاً — مشكلة عابرة أثناء الوصول إلى الخادم — لذا فإن المحاولة مرة أخرى تساعد عادةً.',
    reference: 'مرجع الخطأ:',
    tryAgain: 'حاول مرة أخرى',
    goHome: 'العودة إلى الرئيسية',
  },
};

export default ar;

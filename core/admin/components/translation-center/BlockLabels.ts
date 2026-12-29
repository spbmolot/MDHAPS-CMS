import type { LocaleCode } from '@/lib/i18n';

type Labels = {
  title: string;
  pending: string;
  choose: string;
  local: string;
  assigned: string;
  legacy: string;
  moved: string;
  shared: string;
};

export const blockLabels: Record<LocaleCode, Labels> = {
  en: {
    title: 'Match translated sections to the original',
    pending: 'To review',
    choose: 'Choose the original section',
    local: 'Only in this language',
    assigned: 'Already linked',
    legacy:
      'Some original sections have no ID. Save the original first or ask an administrator to prepare the existing sections, then reload.',
    moved: 'Section moved',
    shared:
      'Studio uses the design of the original section. To style this section separately, mark it as available only in this language.',
  },
  ru: {
    title: 'Сопоставление секций перевода с оригиналом',
    pending: 'Требуют проверки',
    choose: 'Выберите секцию оригинала',
    local: 'Только для этого языка',
    assigned: 'Уже связана',
    legacy:
      'У части секций оригинала нет идентификаторов. Сохраните оригинал или попросите администратора подготовить старые секции, затем обновите страницу.',
    moved: 'Секция перемещена',
    shared:
      'Studio использует оформление оригинала. Для отдельного оформления выберите «Только для этого языка».',
  },
  de: {
    title: 'Übersetzte Abschnitte dem Original zuordnen',
    pending: 'Zu prüfen',
    choose: 'Originalabschnitt wählen',
    local: 'Nur in dieser Sprache',
    assigned: 'Bereits verknüpft',
    legacy:
      'Einigen Originalabschnitten fehlt eine ID. Speichern Sie das Original oder lassen Sie die alten Abschnitte von der Administration vorbereiten. Laden Sie dann die Seite neu.',
    moved: 'Abschnitt verschoben',
    shared:
      'Studio übernimmt die Gestaltung des Originals. Wählen Sie für eine eigene Gestaltung „Nur in dieser Sprache“.',
  },
  fr: {
    title: 'Associer les sections traduites à l’original',
    pending: 'À vérifier',
    choose: 'Choisir la section d’origine',
    local: 'Uniquement dans cette langue',
    assigned: 'Déjà associée',
    legacy:
      'Certaines sections d’origine n’ont pas d’identifiant. Enregistrez l’original ou demandez à un administrateur de préparer les anciennes sections, puis rechargez la page.',
    moved: 'Section déplacée',
    shared:
      'Studio reprend le style d’origine. Pour un style distinct, choisissez « Uniquement dans cette langue ».',
  },
  es: {
    title: 'Vincular las secciones traducidas con el original',
    pending: 'Por revisar',
    choose: 'Elegir la sección original',
    local: 'Solo en este idioma',
    assigned: 'Ya vinculada',
    legacy:
      'Algunas secciones originales no tienen identificador. Guarda el original o pide a un administrador que prepare las secciones antiguas y vuelve a cargar la página.',
    moved: 'Sección movida',
    shared:
      'Studio usa el diseño del original. Para darle un diseño propio, elige «Solo en este idioma».',
  },
  pt: {
    title: 'Associar as seções traduzidas ao original',
    pending: 'Para revisar',
    choose: 'Escolher a seção original',
    local: 'Apenas neste idioma',
    assigned: 'Já associada',
    legacy:
      'Algumas seções originais não têm identificador. Salve o original ou peça a um administrador para preparar as seções antigas e recarregue a página.',
    moved: 'Seção movida',
    shared:
      'O Studio usa o estilo original. Para definir um estilo próprio, escolha “Apenas neste idioma”.',
  },
  ar: {
    title: 'ربط الأقسام المترجمة بالأصل',
    pending: 'بحاجة إلى مراجعة',
    choose: 'اختر القسم الأصلي',
    local: 'لهذه اللغة فقط',
    assigned: 'مرتبط بالفعل',
    legacy:
      'بعض الأقسام الأصلية بلا معرّف. احفظ الأصل أو اطلب من المسؤول تجهيز الأقسام القديمة ثم أعد تحميل الصفحة.',
    moved: 'تم نقل القسم',
    shared: 'يستخدم Studio تصميم القسم الأصلي. لتخصيص التصميم اختر «لهذه اللغة فقط».',
  },
  zh: {
    title: '将翻译的区块与原文匹配',
    pending: '待确认',
    choose: '选择原文区块',
    local: '仅用于此语言',
    assigned: '已关联',
    legacy: '部分原文区块没有标识符。请保存原文，或请管理员处理旧区块，然后重新加载页面。',
    moved: '区块已移动',
    shared: 'Studio 使用原文区块的样式。要单独设置样式，请选择“仅用于此语言”。',
  },
  ja: {
    title: '翻訳したセクションを原文に関連付ける',
    pending: '要確認',
    choose: '原文のセクションを選択',
    local: 'この言語のみ',
    assigned: '関連付け済み',
    legacy:
      '原文に ID のないセクションがあります。原文を保存するか、管理者に既存のセクションの準備を依頼してから、ページを再読み込みしてください。',
    moved: 'セクションを移動',
    shared:
      'Studio では原文のスタイルを使います。個別に設定するには「この言語のみ」を選んでください。',
  },
  hi: {
    title: 'अनूदित अनुभागों को मूल से जोड़ें',
    pending: 'समीक्षा बाकी है',
    choose: 'मूल अनुभाग चुनें',
    local: 'केवल इस भाषा में',
    assigned: 'पहले से जुड़ा है',
    legacy:
      'कुछ मूल अनुभागों की आईडी नहीं है। मूल सामग्री सहेजें या व्यवस्थापक से पुराने अनुभागों को तैयार करने के लिए कहें, फिर पेज दोबारा लोड करें।',
    moved: 'अनुभाग की जगह बदली गई',
    shared: 'Studio मूल अनुभाग की शैली का उपयोग करता है। अलग शैली के लिए “केवल इस भाषा में” चुनें।',
  },
};

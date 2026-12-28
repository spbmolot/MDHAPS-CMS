import type { LocaleCode } from '../../lib/i18n';

type Entry = [title: string, text: string];
type LibraryCopy = {
  types: Record<
    | 'hero'
    | 'features'
    | 'text'
    | 'gallery'
    | 'cta'
    | 'service_grid'
    | 'stats'
    | 'faq'
    | 'steps'
    | 'pricing'
    | 'quote',
    string
  >;
  filters: [all: string, pages: string, sections: string, saved: string];
  search: string;
  clear: string;
  empty: string;
  service: string;
  hero: Entry;
  steps: string;
  process: Entry[];
  pricing: string;
  plans: [Entry, Entry, Entry];
  faq: string;
  questions: Entry[];
  study: string;
  stats: string;
  metrics: Entry[];
  detail: Entry;
  quote: Entry;
  architect: string;
};

export const libraryCopy: Record<LocaleCode, LibraryCopy> = {
  en: {
    types: {
      hero: 'Hero',
      features: 'Features',
      text: 'Text',
      gallery: 'Gallery',
      cta: 'Call to action',
      service_grid: 'Services',
      stats: 'Statistics',
      faq: 'FAQ',
      steps: 'Steps',
      pricing: 'Pricing',
      quote: 'Quote',
    },
    filters: ['All', 'Pages', 'Sections', 'Saved'],
    search: 'Find a layout or section',
    clear: 'Clear search',
    empty: 'No matching templates.',
    service: 'Interior design service',
    hero: [
      'One room, more ways to live',
      'We plan your furniture, lighting and storage around a day in your life.',
    ],
    steps: 'How we design your room',
    process: [
      ['Listen', 'Tell us how you use the room and which pieces you want to keep.'],
      ['Compare', 'Try two layouts and choose where to put your desk and reading chair.'],
      ['Plan', 'Take home a measured drawing and a list of furniture that fits.'],
    ],
    pricing: 'Choose a design package',
    plans: [
      ['Consultation', 'A 60-minute video call and a written action plan.'],
      ['Layout', 'Two room layouts and one round of adjustments.'],
      ['Full room', 'Layout, lighting plan, finishes and shopping list.'],
    ],
    faq: 'Before we start',
    questions: [
      ['What should I send?', 'Share a floor plan with dimensions and a photo from each corner.'],
      [
        'Can we work remotely?',
        'Yes. We share our screen so you can compare the plans side by side.',
      ],
      [
        'Does the price include furniture?',
        'The fee covers design only. You buy furniture directly from the suppliers.',
      ],
    ],
    study: 'Courtyard house · Case study',
    stats: 'The house in figures',
    metrics: [
      ['126 m²', 'Living space'],
      ['4', 'Residents'],
      ['16', 'Weeks of design'],
    ],
    detail: [
      'Room for a tree',
      'We moved the kitchen wall back a metre to keep the roots intact. A low window seat now looks into the maple canopy.',
    ],
    quote: [
      'Project architect',
      'We set the breakfast table by the window so the family could watch the maple change colour.',
    ],
    architect: 'A note from the architect',
  },
  ru: {
    types: {
      hero: 'Обложка',
      features: 'Преимущества',
      text: 'Текст',
      gallery: 'Галерея',
      cta: 'Призыв к действию',
      service_grid: 'Услуги',
      stats: 'Статистика',
      faq: 'Вопросы и ответы',
      steps: 'Этапы',
      pricing: 'Цены',
      quote: 'Цитата',
    },
    filters: ['Все', 'Страницы', 'Секции', 'Мои'],
    search: 'Найти шаблон или секцию',
    clear: 'Очистить поиск',
    empty: 'Подходящих шаблонов нет.',
    service: 'Услуга дизайна интерьера',
    hero: [
      'Одна комната на весь день',
      'Расставим мебель, подберём свет и найдём место для хранения с учётом ваших привычек.',
    ],
    steps: 'Как мы проектируем комнату',
    process: [
      ['Обсуждаем задачу', 'Расскажите, как проходит ваш день и какую мебель вы хотите оставить.'],
      [
        'Сравниваем варианты',
        'Покажем две планировки и вместе выберем место для рабочего стола и кресла.',
      ],
      ['Готовим чертёж', 'Передадим план с размерами и список мебели, которая точно поместится.'],
    ],
    pricing: 'Выберите пакет услуг',
    plans: [
      ['Консультация', 'Часовая видеовстреча и письменный план действий.'],
      ['Планировка', 'Два варианта расстановки мебели и один раунд правок.'],
      ['Весь интерьер', 'Планировка, схема освещения, подбор отделки и список покупок.'],
    ],
    faq: 'Перед началом работы',
    questions: [
      ['Что прислать заранее?', 'План с размерами и фотографии комнаты из каждого угла.'],
      [
        'Можно работать удалённо?',
        'Да. На видеовстрече покажем оба плана на одном экране и сравним их вместе.',
      ],
      [
        'Мебель входит в стоимость?',
        'Цена покрывает проектирование. Мебель вы покупаете напрямую у поставщиков.',
      ],
    ],
    study: 'Дом с двором · Проект',
    stats: 'Дом в цифрах',
    metrics: [
      ['126 м²', 'Жилая площадь'],
      ['4', 'Жильца'],
      ['16', 'Недель проектирования'],
    ],
    detail: [
      'Место для дерева',
      'Чтобы сохранить корни клёна, мы отодвинули стену кухни на метр. Теперь с низкого подоконника видна вся крона.',
    ],
    quote: [
      'Архитектор проекта',
      'Мы поставили стол у окна, чтобы за завтраком семья могла наблюдать, как меняются листья клёна.',
    ],
    architect: 'Слово архитектора',
  },
  zh: {
    types: {
      hero: '首屏',
      features: '特色',
      text: '正文',
      gallery: '图库',
      cta: '行动号召',
      service_grid: '服务',
      stats: '数据',
      faq: '常见问题',
      steps: '步骤',
      pricing: '价格',
      quote: '引言',
    },
    filters: ['全部', '页面', '区块', '已保存'],
    search: '搜索模板或区块',
    clear: '清除搜索',
    empty: '没有匹配的模板。',
    service: '室内设计服务',
    hero: ['一个房间，容纳一天的生活', '我们根据您的日常习惯规划家具、灯光与收纳空间。'],
    steps: '房间设计流程',
    process: [
      ['了解需求', '请告诉我们您平时如何使用房间，以及想保留哪些家具。'],
      ['比较方案', '对比两套布局，一起为书桌和阅读椅找到合适的位置。'],
      ['交付图纸', '您将收到标注尺寸的平面图和尺寸合适的家具清单。'],
    ],
    pricing: '选择设计方案',
    plans: [
      ['设计咨询', '一小时视频咨询和书面行动计划。'],
      ['空间布局', '两套家具布局方案，含一次调整。'],
      ['全屋设计', '空间布局、照明方案、饰面选材及购物清单。'],
    ],
    faq: '开始前的常见问题',
    questions: [
      ['需要准备哪些资料？', '请提供标注尺寸的平面图和从房间各个角落拍摄的照片。'],
      ['可以远程合作吗？', '可以。我们会通过屏幕共享并排展示两套方案，方便您对比。'],
      ['价格含家具吗？', '报价只含设计费，家具由您直接向供应商购买。'],
    ],
    study: '庭院住宅 · 项目案例',
    stats: '住宅数据',
    metrics: [
      ['126 平方米', '居住面积'],
      ['4 人', '居住人数'],
      ['16 周', '设计周期'],
    ],
    detail: [
      '为树留出空间',
      '为了保护枫树的根系，我们将厨房的墙往后移了一米。坐在低矮的窗台上，整片树冠尽收眼底。',
    ],
    quote: ['项目建筑师', '我们把餐桌放在窗边，让一家人吃早餐时可以看着枫叶慢慢变色。'],
    architect: '建筑师手记',
  },
  es: {
    types: {
      hero: 'Portada',
      features: 'Ventajas',
      text: 'Texto',
      gallery: 'Galería',
      cta: 'Llamada a la acción',
      service_grid: 'Servicios',
      stats: 'Cifras',
      faq: 'Preguntas frecuentes',
      steps: 'Pasos',
      pricing: 'Precios',
      quote: 'Cita',
    },
    filters: ['Todo', 'Páginas', 'Secciones', 'Mías'],
    search: 'Buscar plantilla o sección',
    clear: 'Borrar búsqueda',
    empty: 'No hay plantillas que coincidan.',
    service: 'Servicio de interiorismo',
    hero: [
      'Un espacio para todo el día',
      'Diseñamos la distribución, la iluminación y el almacenaje según tu rutina.',
    ],
    steps: 'Cómo diseñamos tu espacio',
    process: [
      ['Escuchamos', 'Cuéntanos cómo usas la habitación y qué muebles quieres conservar.'],
      [
        'Comparamos',
        'Revisamos dos distribuciones para elegir dónde poner el escritorio y el sillón de lectura.',
      ],
      ['Dibujamos', 'Recibes un plano acotado y una lista de muebles que caben en el espacio.'],
    ],
    pricing: 'Elige tu paquete de diseño',
    plans: [
      ['Consulta', 'Videollamada de 60 minutos y plan de acción por escrito.'],
      ['Distribución', 'Dos propuestas de distribución y una ronda de ajustes.'],
      ['Diseño integral', 'Distribución, iluminación, acabados y lista de compras.'],
    ],
    faq: 'Antes de empezar',
    questions: [
      ['¿Qué debo enviar?', 'Un plano con medidas y fotos de la habitación desde cada esquina.'],
      [
        '¿Podemos trabajar a distancia?',
        'Sí. Compartimos la pantalla para comparar los dos planos juntos.',
      ],
      [
        '¿El precio incluye los muebles?',
        'El precio cubre el diseño. Compras los muebles directamente a los proveedores.',
      ],
    ],
    study: 'Casa con patio · Proyecto',
    stats: 'La casa en cifras',
    metrics: [
      ['126 m²', 'Superficie habitable'],
      ['4', 'Habitantes'],
      ['16', 'Semanas de diseño'],
    ],
    detail: [
      'Espacio para un árbol',
      'Retrasamos un metro la pared de la cocina para proteger las raíces del arce. Desde el asiento de la ventana se ve toda la copa.',
    ],
    quote: [
      'Arquitecta del proyecto',
      'Colocamos la mesa junto a la ventana para que la familia pudiera ver cambiar de color las hojas del arce mientras desayuna.',
    ],
    architect: 'Palabras de la arquitecta',
  },
  fr: {
    types: {
      hero: 'Bannière',
      features: 'Atouts',
      text: 'Texte',
      gallery: 'Galerie',
      cta: 'Appel à l’action',
      service_grid: 'Services',
      stats: 'Chiffres',
      faq: 'FAQ',
      steps: 'Étapes',
      pricing: 'Tarifs',
      quote: 'Citation',
    },
    filters: ['Tout', 'Pages', 'Sections', 'À moi'],
    search: 'Chercher un modèle ou une section',
    clear: 'Effacer la recherche',
    empty: 'Aucun modèle ne correspond.',
    service: 'Aménagement intérieur',
    hero: [
      'Une pièce au rythme de vos journées',
      'Nous adaptons le mobilier, les éclairages et les rangements à vos habitudes.',
    ],
    steps: 'Les étapes de la conception',
    process: [
      ['Écouter', 'Décrivez votre quotidien et les meubles que vous souhaitez garder.'],
      [
        'Comparer',
        'Examinez deux plans pour choisir la place du bureau et du fauteuil de lecture.',
      ],
      ['Dessiner', 'Vous recevez un plan coté et une liste de meubles aux bonnes dimensions.'],
    ],
    pricing: 'Choisissez votre formule',
    plans: [
      ['Conseil', 'Une heure en visioconférence et un plan d’action écrit.'],
      ['Agencement', 'Deux propositions d’agencement et une série de retouches.'],
      ['Pièce complète', 'Plan, éclairage, finitions et liste d’achats.'],
    ],
    faq: 'Avant de commencer',
    questions: [
      ['Que dois-je envoyer ?', 'Un plan coté et une photo prise depuis chaque angle de la pièce.'],
      [
        'Peut-on travailler à distance ?',
        'Oui. Le partage d’écran permet de comparer les deux plans côte à côte.',
      ],
      [
        'Le mobilier est-il compris ?',
        'Nos honoraires couvrent la conception. Vous achetez les meubles auprès des fournisseurs.',
      ],
    ],
    study: 'Maison à patio · Projet',
    stats: 'La maison en chiffres',
    metrics: [
      ['126 m²', 'Surface habitable'],
      ['4', 'Habitants'],
      ['16', 'Semaines de conception'],
    ],
    detail: [
      'Une place pour l’arbre',
      'Nous avons reculé le mur de la cuisine d’un mètre pour préserver les racines de l’érable. La banquette sous la fenêtre donne sur le feuillage.',
    ],
    quote: [
      'Architecte du projet',
      'Nous avons placé la table près de la fenêtre pour que la famille puisse suivre les couleurs de l’érable au petit déjeuner.',
    ],
    architect: 'Le mot de l’architecte',
  },
  de: {
    types: {
      hero: 'Titelbereich',
      features: 'Vorteile',
      text: 'Text',
      gallery: 'Galerie',
      cta: 'Handlungsaufruf',
      service_grid: 'Leistungen',
      stats: 'Zahlen',
      faq: 'Häufige Fragen',
      steps: 'Ablauf',
      pricing: 'Preise',
      quote: 'Zitat',
    },
    filters: ['Alle', 'Seiten', 'Abschnitte', 'Meine'],
    search: 'Vorlage oder Abschnitt suchen',
    clear: 'Suche löschen',
    empty: 'Keine passenden Vorlagen.',
    service: 'Innenräume gestalten',
    hero: [
      'Ein Raum für den ganzen Tag',
      'Wir planen Möbel, Licht und Stauraum passend zu Ihrem Tagesablauf.',
    ],
    steps: 'So planen wir Ihren Raum',
    process: [
      ['Zuhören', 'Erzählen Sie uns, wie Sie den Raum nutzen und welche Möbel bleiben sollen.'],
      [
        'Vergleichen',
        'Prüfen Sie zwei Grundrisse und wählen Sie den Platz für Schreibtisch und Lesesessel.',
      ],
      ['Zeichnen', 'Sie erhalten einen bemaßten Plan und eine Liste passender Möbel.'],
    ],
    pricing: 'Wählen Sie Ihr Planungspaket',
    plans: [
      ['Beratung', '60 Minuten Videoberatung und ein schriftlicher Arbeitsplan.'],
      ['Raumplanung', 'Zwei Grundrisse und eine Korrekturrunde.'],
      ['Komplettpaket', 'Grundriss, Lichtplanung, Materialauswahl und Einkaufsliste.'],
    ],
    faq: 'Vor dem Start',
    questions: [
      [
        'Welche Unterlagen brauchen Sie?',
        'Einen bemaßten Grundriss und je ein Foto aus jeder Ecke des Raums.',
      ],
      [
        'Geht das auch online?',
        'Ja. Wir teilen unseren Bildschirm und vergleichen beide Pläne direkt miteinander.',
      ],
      [
        'Sind Möbel im Preis enthalten?',
        'Der Preis umfasst die Planung. Die Möbel kaufen Sie direkt bei den Anbietern.',
      ],
    ],
    study: 'Hofhaus · Projekt',
    stats: 'Das Haus in Zahlen',
    metrics: [
      ['126 m²', 'Wohnfläche'],
      ['4', 'Bewohner'],
      ['16', 'Wochen Planung'],
    ],
    detail: [
      'Platz für einen Baum',
      'Wir rückten die Küchenwand einen Meter zurück, um die Wurzeln des Ahorns zu schützen. Vom Fensterplatz aus sieht man die ganze Baumkrone.',
    ],
    quote: [
      'Projektarchitektin',
      'Wir stellten den Tisch ans Fenster, damit die Familie beim Frühstück beobachten kann, wie sich die Ahornblätter verfärben.',
    ],
    architect: 'Die Architektin erzählt',
  },
  pt: {
    types: {
      hero: 'Capa',
      features: 'Destaques',
      text: 'Texto',
      gallery: 'Galeria',
      cta: 'Chamada para ação',
      service_grid: 'Serviços',
      stats: 'Estatísticas',
      faq: 'Dúvidas frequentes',
      steps: 'Etapas',
      pricing: 'Preços',
      quote: 'Citação',
    },
    filters: ['Tudo', 'Páginas', 'Seções', 'Minhas'],
    search: 'Buscar modelo ou seção',
    clear: 'Limpar busca',
    empty: 'Nenhum modelo encontrado.',
    service: 'Serviço de design de interiores',
    hero: [
      'Um ambiente para o dia inteiro',
      'Planejamos os móveis, a iluminação e o espaço para guardar objetos de acordo com sua rotina.',
    ],
    steps: 'Como projetamos seu ambiente',
    process: [
      ['Escutar', 'Conte como você usa o espaço e quais móveis quer manter.'],
      [
        'Comparar',
        'Compare duas plantas e escolha o lugar da escrivaninha e da poltrona de leitura.',
      ],
      ['Desenhar', 'Você recebe uma planta com medidas e uma lista de móveis que cabem no espaço.'],
    ],
    pricing: 'Escolha seu pacote',
    plans: [
      ['Consultoria', 'Uma hora de videochamada e um plano de ação por escrito.'],
      ['Distribuição', 'Duas opções de planta e uma rodada de ajustes.'],
      ['Ambiente completo', 'Planta, iluminação, acabamentos e lista de compras.'],
    ],
    faq: 'Antes de começar',
    questions: [
      ['O que preciso enviar?', 'Uma planta com medidas e fotos de cada canto do ambiente.'],
      [
        'Podemos trabalhar à distância?',
        'Sim. Compartilhamos a tela para comparar as duas plantas lado a lado.',
      ],
      [
        'O preço inclui os móveis?',
        'O valor cobre o projeto. Você compra os móveis diretamente dos fornecedores.',
      ],
    ],
    study: 'Casa com pátio · Projeto',
    stats: 'A casa em números',
    metrics: [
      ['126 m²', 'Área útil'],
      ['4', 'Moradores'],
      ['16', 'Semanas de projeto'],
    ],
    detail: [
      'Espaço para uma árvore',
      'Recuamos a parede da cozinha um metro para preservar as raízes do bordo. Do banco da janela se vê toda a copa.',
    ],
    quote: [
      'Arquiteta do projeto',
      'Colocamos a mesa junto à janela para que a família pudesse acompanhar a mudança de cor das folhas durante o café da manhã.',
    ],
    architect: 'A palavra da arquiteta',
  },
  ja: {
    types: {
      hero: 'メインビジュアル',
      features: '特徴',
      text: '本文',
      gallery: 'ギャラリー',
      cta: '行動喚起',
      service_grid: 'サービス',
      stats: '統計',
      faq: 'よくある質問',
      steps: '手順',
      pricing: '料金',
      quote: '引用',
    },
    filters: ['すべて', 'ページ', 'セクション', '保存済み'],
    search: 'テンプレートやセクションを検索',
    clear: '検索をクリア',
    empty: '一致するテンプレートはありません。',
    service: 'インテリア設計サービス',
    hero: [
      '一日を心地よく過ごす部屋',
      '毎日の暮らしに合わせて家具の配置、照明、収納を計画します。',
    ],
    steps: '部屋づくりの流れ',
    process: [
      ['ヒアリング', '部屋での過ごし方や、これからも使いたい家具をお聞かせください。'],
      ['プランの比較', '二つの配置案を比べて、机や読書椅子の位置を一緒に決めます。'],
      ['図面のお渡し', '寸法入りの図面と、空間に合う家具のリストをお渡しします。'],
    ],
    pricing: '選べる設計プラン',
    plans: [
      ['ご相談', '60分のビデオ通話と、今後の進め方をまとめた書面。'],
      ['レイアウト', '家具の配置案を二つご提案。修正は1回まで。'],
      ['一室まるごと', 'レイアウト、照明計画、仕上げ材の選定、購入リスト。'],
    ],
    faq: 'ご依頼前のよくある質問',
    questions: [
      [
        '事前に何を送ればいいですか？',
        '寸法入りの間取り図と、部屋の四隅から撮った写真をお送りください。',
      ],
      ['オンラインで進められますか？', 'はい。画面を共有し、二つの図面を並べて比較できます。'],
      ['家具代は含まれますか？', '料金は設計料のみです。家具は販売店から直接ご購入ください。'],
    ],
    study: '中庭の家 · 施工事例',
    stats: '数字で見る住まい',
    metrics: [
      ['126 m²', '居住面積'],
      ['4人', '家族構成'],
      ['16週間', '設計期間'],
    ],
    detail: [
      '木のための余白',
      'カエデの根を守るため、キッチンの壁を1メートル後退させました。窓辺のベンチから枝葉の広がりを一望できます。',
    ],
    quote: [
      '担当建築家',
      '朝食をとりながら家族でカエデの色づきを楽しめるよう、窓辺にテーブルを置きました。',
    ],
    architect: '建築家の言葉',
  },
  ar: {
    types: {
      hero: 'الغلاف',
      features: 'المزايا',
      text: 'نص',
      gallery: 'المعرض',
      cta: 'دعوة لاتخاذ إجراء',
      service_grid: 'الخدمات',
      stats: 'إحصاءات',
      faq: 'أسئلة شائعة',
      steps: 'الخطوات',
      pricing: 'الأسعار',
      quote: 'اقتباس',
    },
    filters: ['الكل', 'الصفحات', 'الأقسام', 'المحفوظة'],
    search: 'ابحث عن قالب أو قسم',
    clear: 'مسح البحث',
    empty: 'لا توجد قوالب مطابقة.',
    service: 'خدمة التصميم الداخلي',
    hero: [
      'غرفة واحدة لكل أوقات اليوم',
      'نخطط لتوزيع الأثاث والإضاءة ومساحات التخزين بما يناسب روتينك اليومي.',
    ],
    steps: 'كيف نصمم غرفتك',
    process: [
      ['نستمع إليك', 'أخبرنا كيف تستخدم الغرفة وأي قطع أثاث ترغب في الاحتفاظ بها.'],
      ['نقارن الخيارات', 'نراجع مخططين معًا لاختيار مكان المكتب وكرسي القراءة.'],
      ['نرسم المخطط', 'تتسلم مخططًا بالأبعاد وقائمة بأثاث يناسب المساحة.'],
    ],
    pricing: 'اختر باقة التصميم',
    plans: [
      ['استشارة', 'مكالمة فيديو لمدة ساعة وخطة عمل مكتوبة.'],
      ['توزيع الأثاث', 'مقترحان لتوزيع الأثاث وجولة تعديلات واحدة.'],
      ['تصميم كامل للغرفة', 'توزيع الأثاث ومخطط الإضاءة والتشطيبات وقائمة المشتريات.'],
    ],
    faq: 'أسئلة قبل البدء',
    questions: [
      ['ماذا أرسل مسبقًا؟', 'أرسل مخططًا بالأبعاد وصورة من كل زاوية في الغرفة.'],
      ['هل يمكننا العمل عن بُعد؟', 'نعم. نشارك الشاشة لمقارنة المخططين جنبًا إلى جنب.'],
      ['هل يشمل السعر الأثاث؟', 'يغطي السعر التصميم فقط. تشتري الأثاث من الموردين مباشرة.'],
    ],
    study: 'منزل بفناء داخلي · دراسة حالة',
    stats: 'المنزل بالأرقام',
    metrics: [
      ['١٢٦ م²', 'مساحة المعيشة'],
      ['٤', 'عدد السكان'],
      ['١٦', 'أسابيع التصميم'],
    ],
    detail: [
      'مساحة للشجرة',
      'أزحنا جدار المطبخ مترًا لحماية جذور شجرة القيقب. ومن المقعد بجوار النافذة يمكن رؤية تاج الشجرة بأكمله.',
    ],
    quote: [
      'مهندسة المشروع',
      'وضعنا الطاولة بجانب النافذة ليتمكن أفراد الأسرة من متابعة تغير ألوان أوراق القيقب أثناء الإفطار.',
    ],
    architect: 'كلمة المهندسة',
  },
  hi: {
    types: {
      hero: 'कवर',
      features: 'विशेषताएँ',
      text: 'लेख',
      gallery: 'गैलरी',
      cta: 'कार्रवाई का आह्वान',
      service_grid: 'सेवाएँ',
      stats: 'आँकड़े',
      faq: 'आम सवाल',
      steps: 'चरण',
      pricing: 'कीमतें',
      quote: 'उद्धरण',
    },
    filters: ['सभी', 'पेज', 'सेक्शन', 'सहेजे गए'],
    search: 'टेम्पलेट या सेक्शन खोजें',
    clear: 'खोज साफ़ करें',
    empty: 'इस खोज से कोई टेम्पलेट नहीं मिला।',
    service: 'इंटीरियर डिज़ाइन सेवा',
    hero: [
      'दिन भर के लिए एक कमरा',
      'आपकी दिनचर्या के अनुसार हम फ़र्नीचर, रोशनी और सामान रखने की जगह तय करते हैं।',
    ],
    steps: 'आपके कमरे का डिज़ाइन कैसे बनता है',
    process: [
      [
        'ज़रूरतें समझना',
        'बताएँ कि आप कमरे का इस्तेमाल कैसे करते हैं और कौन सा फ़र्नीचर रखना चाहते हैं।',
      ],
      ['विकल्पों की तुलना', 'दो नक्शों की तुलना करके मेज़ और पढ़ने की कुर्सी की जगह चुनें।'],
      [
        'नक्शा तैयार करना',
        'आपको नाप के साथ नक्शा और कमरे में फ़िट होने वाले फ़र्नीचर की सूची मिलेगी।',
      ],
    ],
    pricing: 'अपना डिज़ाइन पैकेज चुनें',
    plans: [
      ['परामर्श', 'एक घंटे की वीडियो कॉल और आगे के काम की लिखित योजना।'],
      ['लेआउट', 'फ़र्नीचर लगाने के दो विकल्प और एक बार बदलाव की सुविधा।'],
      ['पूरा कमरा', 'लेआउट, रोशनी की योजना, फ़िनिश और खरीदारी की सूची।'],
    ],
    faq: 'शुरू करने से पहले',
    questions: [
      ['पहले क्या भेजना होगा?', 'नाप के साथ कमरे का नक्शा और हर कोने से ली गई एक तस्वीर भेजें।'],
      [
        'क्या हम ऑनलाइन काम कर सकते हैं?',
        'हाँ। हम स्क्रीन साझा करके दोनों नक्शों को साथ रखकर देखेंगे।',
      ],
      [
        'क्या कीमत में फ़र्नीचर शामिल है?',
        'यह शुल्क सिर्फ़ डिज़ाइन का है। फ़र्नीचर आप सीधे विक्रेताओं से खरीदेंगे।',
      ],
    ],
    study: 'आँगन वाला घर · परियोजना',
    stats: 'आँकड़ों में घर',
    metrics: [
      ['126 वर्ग मीटर', 'रहने की जगह'],
      ['4', 'निवासी'],
      ['16', 'डिज़ाइन में लगे हफ़्ते'],
    ],
    detail: [
      'पेड़ के लिए जगह',
      'मेपल की जड़ों को सुरक्षित रखने के लिए हमने रसोई की दीवार एक मीटर पीछे कर दी। खिड़की के पास बैठकर अब पूरा पेड़ दिखता है।',
    ],
    quote: [
      'परियोजना की वास्तुकार',
      'हमने मेज़ खिड़की के पास रखी ताकि परिवार नाश्ता करते समय मेपल की पत्तियों को रंग बदलते देख सके।',
    ],
    architect: 'वास्तुकार की बात',
  },
};

import type { LocaleCode } from '@/lib/i18n';

const en = {
  progress: 'Text completion',
  matches: 'Empty text does not count. Publishing accepts text that matches the source.',
  changes: 'Source changes',
  before: 'Before',
  after: 'Now',
  translation: 'Saved translation',
  unavailable:
    'The previous source is unavailable. Check the translation against the current source.',
  equal: 'The translatable fields of the source have not changed.',
  truncated: 'Only the first 100 changes are shown. Check the full source too.',
  failed: 'Could not load the comparison.',
  conflict:
    'The source changed while you were editing. Your edits are still here. Review the new source before saving.',
  numbers:
    'The translation still contains a number removed from the source. Keep it intentionally?',
  review: 'I reviewed the new source',
  sourceFailed: 'Could not load the new source. Your edits are still here.',
  more: 'Show more',
  less: 'Show less',
};

export const diffLabels = {
  en,
  ru: {
    progress: 'Заполнено текстов',
    matches:
      'Пустой текст не учитывается. Публикуя перевод, вы подтверждаете совпадения с оригиналом.',
    changes: 'Изменения оригинала',
    before: 'Было',
    after: 'Стало',
    translation: 'Сохранённый перевод',
    unavailable: 'Предыдущая версия оригинала недоступна. Сверьте перевод с текущим текстом.',
    equal: 'Переводимые поля оригинала не изменились.',
    truncated: 'Показаны первые 100 изменений. Проверьте также полный текст оригинала.',
    failed: 'Не удалось загрузить сравнение.',
    conflict:
      'Пока вы работали, оригинал изменился. Ваши правки остались в форме. Перед сохранением проверьте новый оригинал.',
    numbers:
      'В переводе осталось число из прежней версии оригинала. Подтверждаете, что его нужно оставить?',
    review: 'Новый оригинал проверен',
    sourceFailed: 'Не удалось загрузить новый оригинал. Ваши правки остались в форме.',
    more: 'Показать ещё',
    less: 'Свернуть',
  },
  zh: {
    progress: '文本完成度',
    matches: '空白文本不计入进度。发布即表示确认保留与原文相同的文本。',
    changes: '原文改动',
    before: '之前',
    after: '现在',
    translation: '已保存的译文',
    unavailable: '无法获取旧版原文。请对照当前原文检查译文。',
    equal: '原文中需要翻译的字段没有变化。',
    truncated: '仅显示前 100 处改动。请同时检查完整原文。',
    failed: '无法加载对比内容。',
    conflict: '编辑期间原文发生了变化。你的修改仍在表单中，请核对新原文后再保存。',
    numbers: '译文中仍有原文已删除的数字。确定保留吗？',
    review: '已核对新原文',
    sourceFailed: '无法加载新原文。你的修改仍在表单中。',
    more: '展开',
    less: '收起',
  },
  es: {
    progress: 'Textos completados',
    matches: 'El texto vacío no cuenta. Al publicar, aceptas el texto idéntico al original.',
    changes: 'Cambios en el original',
    before: 'Antes',
    after: 'Ahora',
    translation: 'Traducción guardada',
    unavailable:
      'La versión anterior no está disponible. Compara la traducción con el original actual.',
    equal: 'Los campos traducibles del original no han cambiado.',
    truncated: 'Solo se muestran los primeros 100 cambios. Revisa también el original completo.',
    failed: 'No se pudo cargar la comparación.',
    conflict:
      'El original cambió durante la edición. Tus cambios siguen en el formulario. Revisa el nuevo original antes de guardar.',
    numbers: 'La traducción conserva una cifra de la versión anterior. ¿Quieres mantenerla?',
    review: 'Ya revisé el nuevo original',
    sourceFailed: 'No se pudo cargar el nuevo original. Tus cambios siguen en el formulario.',
    more: 'Mostrar más',
    less: 'Mostrar menos',
  },
  fr: {
    progress: 'Textes complétés',
    matches:
      'Les textes vides ne comptent pas. Publier confirme les textes identiques à l’original.',
    changes: 'Modifications de l’original',
    before: 'Avant',
    after: 'Maintenant',
    translation: 'Traduction enregistrée',
    unavailable:
      'La version précédente est indisponible. Comparez la traduction avec l’original actuel.',
    equal: 'Les champs à traduire de l’original sont inchangés.',
    truncated:
      'Seules les 100 premières modifications sont affichées. Vérifiez aussi le texte complet.',
    failed: 'Impossible de charger la comparaison.',
    conflict:
      'L’original a changé pendant la saisie. Vos modifications sont toujours dans le formulaire. Vérifiez le nouvel original avant d’enregistrer.',
    numbers:
      'La traduction contient encore un nombre de l’ancien texte. Voulez-vous le conserver ?',
    review: 'J’ai vérifié le nouvel original',
    sourceFailed:
      'Impossible de charger le nouvel original. Vos modifications sont toujours dans le formulaire.',
    more: 'Afficher plus',
    less: 'Réduire',
  },
  de: {
    progress: 'Ausgefüllte Texte',
    matches:
      'Leere Texte zählen nicht. Mit der Veröffentlichung bestätigen Sie Übereinstimmungen mit dem Original.',
    changes: 'Änderungen im Original',
    before: 'Vorher',
    after: 'Jetzt',
    translation: 'Gespeicherte Übersetzung',
    unavailable:
      'Die frühere Fassung ist nicht verfügbar. Vergleichen Sie die Übersetzung mit dem aktuellen Original.',
    equal: 'Die übersetzbaren Felder des Originals sind unverändert.',
    truncated:
      'Nur die ersten 100 Änderungen werden angezeigt. Prüfen Sie auch das vollständige Original.',
    failed: 'Der Vergleich konnte nicht geladen werden.',
    conflict:
      'Das Original wurde während der Bearbeitung geändert. Ihre Eingaben sind noch im Formular. Prüfen Sie das neue Original vor dem Speichern.',
    numbers:
      'Die Übersetzung enthält noch eine Zahl aus der alten Fassung. Soll sie erhalten bleiben?',
    review: 'Neues Original geprüft',
    sourceFailed:
      'Das neue Original konnte nicht geladen werden. Ihre Eingaben sind noch im Formular.',
    more: 'Mehr anzeigen',
    less: 'Weniger anzeigen',
  },
  pt: {
    progress: 'Textos preenchidos',
    matches:
      'Textos vazios não contam. Ao publicar, você confirma os textos idênticos ao original.',
    changes: 'Alterações no original',
    before: 'Antes',
    after: 'Agora',
    translation: 'Tradução salva',
    unavailable: 'A versão anterior está indisponível. Confira a tradução com o original atual.',
    equal: 'Os campos traduzíveis do original não mudaram.',
    truncated:
      'Apenas as primeiras 100 alterações são exibidas. Confira também o original completo.',
    failed: 'Não foi possível carregar a comparação.',
    conflict:
      'O original mudou durante a edição. Suas alterações continuam no formulário. Confira o novo original antes de salvar.',
    numbers: 'A tradução mantém um número da versão anterior. Deseja mantê-lo?',
    review: 'Já conferi o novo original',
    sourceFailed:
      'Não foi possível carregar o novo original. Suas alterações continuam no formulário.',
    more: 'Mostrar mais',
    less: 'Mostrar menos',
  },
  ja: {
    progress: 'テキストの入力率',
    matches: '空欄は集計に含まれません。公開すると原文と同じテキストも承認されます。',
    changes: '原文の変更点',
    before: '変更前',
    after: '変更後',
    translation: '保存済みの翻訳',
    unavailable: '以前の原文を取得できません。現在の原文と翻訳を照合してください。',
    equal: '原文の翻訳対象の項目に変更はありません。',
    truncated: '最初の100件の変更のみを表示しています。原文全体もご確認ください。',
    failed: '比較を読み込めませんでした。',
    conflict:
      '編集中に原文が変更されました。編集内容はフォームに残っています。新しい原文を確認してから保存してください。',
    numbers: '翻訳に変更前の数値が残っています。意図して残しますか？',
    review: '新しい原文を確認しました',
    sourceFailed: '新しい原文を読み込めませんでした。編集内容はフォームに残っています。',
    more: 'もっと見る',
    less: '折りたたむ',
  },
  ar: {
    progress: 'اكتمال النصوص',
    matches: 'لا يُحتسب النص الفارغ. عند النشر، تؤكد اعتماد النصوص المطابقة للأصل.',
    changes: 'تغييرات النص الأصلي',
    before: 'سابقًا',
    after: 'الآن',
    translation: 'الترجمة المحفوظة',
    unavailable: 'النسخة السابقة غير متاحة. راجع الترجمة مقارنةً بالنص الأصلي الحالي.',
    equal: 'لم تتغيّر الحقول القابلة للترجمة في النص الأصلي.',
    truncated: 'تظهر أول 100 تغيير فقط. راجع النص الأصلي كاملًا أيضًا.',
    failed: 'تعذّر تحميل المقارنة.',
    conflict:
      'تغيّر النص الأصلي أثناء التحرير. تعديلاتك ما زالت في النموذج. راجع النص الجديد قبل الحفظ.',
    numbers: 'لا يزال هناك رقم من النص الأصلي السابق في الترجمة. هل تريد الاحتفاظ به؟',
    review: 'راجعت النص الأصلي الجديد',
    sourceFailed: 'تعذّر تحميل النص الأصلي الجديد. تعديلاتك ما زالت في النموذج.',
    more: 'عرض المزيد',
    less: 'عرض أقل',
  },
  hi: {
    progress: 'भरे गए टेक्स्ट',
    matches:
      'खाली टेक्स्ट नहीं गिना जाता। प्रकाशित करने पर मूल पाठ से मेल खाने वाले टेक्स्ट की पुष्टि होती है।',
    changes: 'मूल पाठ में बदलाव',
    before: 'पहले',
    after: 'अब',
    translation: 'सहेजा गया अनुवाद',
    unavailable: 'मूल पाठ का पिछला संस्करण उपलब्ध नहीं है। मौजूदा मूल पाठ से अनुवाद मिलाएँ।',
    equal: 'मूल पाठ के अनुवाद योग्य फ़ील्ड नहीं बदले हैं।',
    truncated: 'केवल पहले 100 बदलाव दिखाए गए हैं। पूरा मूल पाठ भी जाँचें।',
    failed: 'तुलना लोड नहीं हो सकी।',
    conflict:
      'संपादन के दौरान मूल पाठ बदल गया है। आपके बदलाव अभी भी फ़ॉर्म में हैं। सहेजने से पहले नया मूल पाठ जाँचें।',
    numbers: 'अनुवाद में पुराने मूल पाठ की संख्या अभी भी है। क्या आप इसे रखना चाहते हैं?',
    review: 'मैंने नया मूल पाठ जाँच लिया है',
    sourceFailed: 'नया मूल पाठ लोड नहीं हो सका। आपके बदलाव अभी भी फ़ॉर्म में हैं।',
    more: 'और दिखाएँ',
    less: 'कम दिखाएँ',
  },
} satisfies Record<LocaleCode, typeof en>;

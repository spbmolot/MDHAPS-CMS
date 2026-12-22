import type { LocaleCode } from '@/lib/i18n';

const en = {
  changes: 'Source changes',
  before: 'Before',
  after: 'Now',
  translation: 'Saved translation',
  unavailable:
    'The previous source is unavailable. Check the translation against the current source.',
  equal: 'The source version changed, but the fields are the same.',
  truncated: 'Only the first 100 changes are shown. Check the full source too.',
  failed: 'Could not load the comparison.',
  conflict:
    'The source changed while you were editing. Your edits are still here. Review the new source before saving.',
  review: 'I reviewed the new source',
  sourceFailed: 'Could not load the new source. Your edits are still here.',
  more: 'Show more',
  less: 'Show less',
};

export const diffLabels = {
  en,
  ru: {
    changes: 'Изменения оригинала',
    before: 'Было',
    after: 'Стало',
    translation: 'Сохранённый перевод',
    unavailable: 'Предыдущая версия оригинала недоступна. Сверьте перевод с текущим текстом.',
    equal: 'Версия оригинала изменилась, содержимое полей осталось прежним.',
    truncated: 'Показаны первые 100 изменений. Проверьте также полный текст оригинала.',
    failed: 'Не удалось загрузить сравнение.',
    conflict:
      'Пока вы работали, оригинал изменился. Ваши правки остались в форме. Перед сохранением проверьте новый оригинал.',
    review: 'Новый оригинал проверен',
    sourceFailed: 'Не удалось загрузить новый оригинал. Ваши правки остались в форме.',
    more: 'Показать ещё',
    less: 'Свернуть',
  },
  zh: {
    changes: '原文改动',
    before: '之前',
    after: '现在',
    translation: '已保存的译文',
    unavailable: '无法获取旧版原文。请对照当前原文检查译文。',
    equal: '原文版本已更新，但字段内容未变。',
    truncated: '仅显示前 100 处改动。请同时检查完整原文。',
    failed: '无法加载对比内容。',
    conflict: '编辑期间原文发生了变化。你的修改仍在表单中，请核对新原文后再保存。',
    review: '已核对新原文',
    sourceFailed: '无法加载新原文。你的修改仍在表单中。',
    more: '展开',
    less: '收起',
  },
  es: {
    changes: 'Cambios en el original',
    before: 'Antes',
    after: 'Ahora',
    translation: 'Traducción guardada',
    unavailable:
      'La versión anterior no está disponible. Compara la traducción con el original actual.',
    equal: 'Cambió la versión del original, pero los campos son iguales.',
    truncated: 'Solo se muestran los primeros 100 cambios. Revisa también el original completo.',
    failed: 'No se pudo cargar la comparación.',
    conflict:
      'El original cambió durante la edición. Tus cambios siguen en el formulario. Revisa el nuevo original antes de guardar.',
    review: 'Ya revisé el nuevo original',
    sourceFailed: 'No se pudo cargar el nuevo original. Tus cambios siguen en el formulario.',
    more: 'Mostrar más',
    less: 'Mostrar menos',
  },
  fr: {
    changes: 'Modifications de l’original',
    before: 'Avant',
    after: 'Maintenant',
    translation: 'Traduction enregistrée',
    unavailable:
      'La version précédente est indisponible. Comparez la traduction avec l’original actuel.',
    equal: 'La version de l’original a changé, mais les champs sont identiques.',
    truncated:
      'Seules les 100 premières modifications sont affichées. Vérifiez aussi le texte complet.',
    failed: 'Impossible de charger la comparaison.',
    conflict:
      'L’original a changé pendant la saisie. Vos modifications sont toujours dans le formulaire. Vérifiez le nouvel original avant d’enregistrer.',
    review: 'J’ai vérifié le nouvel original',
    sourceFailed:
      'Impossible de charger le nouvel original. Vos modifications sont toujours dans le formulaire.',
    more: 'Afficher plus',
    less: 'Réduire',
  },
  de: {
    changes: 'Änderungen im Original',
    before: 'Vorher',
    after: 'Jetzt',
    translation: 'Gespeicherte Übersetzung',
    unavailable:
      'Die frühere Fassung ist nicht verfügbar. Vergleichen Sie die Übersetzung mit dem aktuellen Original.',
    equal: 'Die Version des Originals hat sich geändert, die Felder sind gleich geblieben.',
    truncated:
      'Nur die ersten 100 Änderungen werden angezeigt. Prüfen Sie auch das vollständige Original.',
    failed: 'Der Vergleich konnte nicht geladen werden.',
    conflict:
      'Das Original wurde während der Bearbeitung geändert. Ihre Eingaben sind noch im Formular. Prüfen Sie das neue Original vor dem Speichern.',
    review: 'Neues Original geprüft',
    sourceFailed:
      'Das neue Original konnte nicht geladen werden. Ihre Eingaben sind noch im Formular.',
    more: 'Mehr anzeigen',
    less: 'Weniger anzeigen',
  },
  pt: {
    changes: 'Alterações no original',
    before: 'Antes',
    after: 'Agora',
    translation: 'Tradução salva',
    unavailable: 'A versão anterior está indisponível. Confira a tradução com o original atual.',
    equal: 'A versão do original mudou, mas os campos continuam iguais.',
    truncated:
      'Apenas as primeiras 100 alterações são exibidas. Confira também o original completo.',
    failed: 'Não foi possível carregar a comparação.',
    conflict:
      'O original mudou durante a edição. Suas alterações continuam no formulário. Confira o novo original antes de salvar.',
    review: 'Já conferi o novo original',
    sourceFailed:
      'Não foi possível carregar o novo original. Suas alterações continuam no formulário.',
    more: 'Mostrar mais',
    less: 'Mostrar menos',
  },
  ja: {
    changes: '原文の変更点',
    before: '変更前',
    after: '変更後',
    translation: '保存済みの翻訳',
    unavailable: '以前の原文を取得できません。現在の原文と翻訳を照合してください。',
    equal: '原文のバージョンは変わりましたが、項目の内容は同じです。',
    truncated: '最初の100件の変更のみを表示しています。原文全体もご確認ください。',
    failed: '比較を読み込めませんでした。',
    conflict:
      '編集中に原文が変更されました。編集内容はフォームに残っています。新しい原文を確認してから保存してください。',
    review: '新しい原文を確認しました',
    sourceFailed: '新しい原文を読み込めませんでした。編集内容はフォームに残っています。',
    more: 'もっと見る',
    less: '折りたたむ',
  },
  ar: {
    changes: 'تغييرات النص الأصلي',
    before: 'سابقًا',
    after: 'الآن',
    translation: 'الترجمة المحفوظة',
    unavailable: 'النسخة السابقة غير متاحة. راجع الترجمة مقارنةً بالنص الأصلي الحالي.',
    equal: 'تغيّر إصدار النص الأصلي وبقيت الحقول كما هي.',
    truncated: 'تظهر أول 100 تغيير فقط. راجع النص الأصلي كاملًا أيضًا.',
    failed: 'تعذّر تحميل المقارنة.',
    conflict:
      'تغيّر النص الأصلي أثناء التحرير. تعديلاتك ما زالت في النموذج. راجع النص الجديد قبل الحفظ.',
    review: 'راجعت النص الأصلي الجديد',
    sourceFailed: 'تعذّر تحميل النص الأصلي الجديد. تعديلاتك ما زالت في النموذج.',
    more: 'عرض المزيد',
    less: 'عرض أقل',
  },
  hi: {
    changes: 'मूल पाठ में बदलाव',
    before: 'पहले',
    after: 'अब',
    translation: 'सहेजा गया अनुवाद',
    unavailable: 'मूल पाठ का पिछला संस्करण उपलब्ध नहीं है। मौजूदा मूल पाठ से अनुवाद मिलाएँ।',
    equal: 'मूल पाठ का संस्करण बदला है, लेकिन फ़ील्ड पहले जैसे हैं।',
    truncated: 'केवल पहले 100 बदलाव दिखाए गए हैं। पूरा मूल पाठ भी जाँचें।',
    failed: 'तुलना लोड नहीं हो सकी।',
    conflict:
      'संपादन के दौरान मूल पाठ बदल गया है। आपके बदलाव अभी भी फ़ॉर्म में हैं। सहेजने से पहले नया मूल पाठ जाँचें।',
    review: 'मैंने नया मूल पाठ जाँच लिया है',
    sourceFailed: 'नया मूल पाठ लोड नहीं हो सका। आपके बदलाव अभी भी फ़ॉर्म में हैं।',
    more: 'और दिखाएँ',
    less: 'कम दिखाएँ',
  },
} satisfies Record<LocaleCode, typeof en>;

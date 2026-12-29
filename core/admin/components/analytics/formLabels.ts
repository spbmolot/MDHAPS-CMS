import type { LocaleCode } from '@/lib/i18n';

export type FormWarning =
  | 'missing'
  | 'pending'
  | 'unmatched'
  | 'unknown_locale'
  | 'truncated'
  | 'legacy';

type Labels = Record<FormWarning | 'unpaired' | 'abandoned' | 'incomplete' | 'changed', string>;

export const formLabels: Record<LocaleCode, Labels> = {
  en: {
    abandoned: 'Abandoned',
    incomplete: 'Partial data',
    unpaired: 'Attempts without a recorded opening',
    missing: 'No form events were recorded. Conversion is unknown.',
    pending: 'Some visitors can still submit within 30 minutes of opening the form.',
    unmatched: 'Some attempts lack an opening event. They are excluded from the counts.',
    unknown_locale: 'The language of some attempts is unknown.',
    truncated: 'Only the 30 most opened combinations of form, version and language are shown.',
    legacy: 'This archive combines languages. Conversion by language is unavailable.',
    changed: 'The form has changed since the report. You are editing the current version.',
  },
  ru: {
    abandoned: 'Отказы',
    incomplete: 'Неполные данные',
    unpaired: 'Попытки без записи об открытии',
    missing: 'События форм не зафиксированы. Конверсия неизвестна.',
    pending: 'У части посетителей ещё есть время на отправку в пределах 30 минут с открытия формы.',
    unmatched: 'Для части попыток нет записи об открытии. Счётчики их не учитывают.',
    unknown_locale: 'Для части попыток неизвестен язык.',
    truncated: 'Показаны 30 сочетаний формы, версии и языка с наибольшим числом открытий.',
    legacy: 'В этом архиве языки объединены. Конверсия по языкам неизвестна.',
    changed: 'С момента отчёта форма изменилась. Вы редактируете текущую версию.',
  },
  de: {
    abandoned: 'Abbrüche',
    incomplete: 'Unvollständige Daten',
    unpaired: 'Versuche ohne erfasste Öffnung',
    missing: 'Keine Formularereignisse erfasst. Die Abschlussrate ist unbekannt.',
    pending:
      'Einige Besucher können das Formular noch innerhalb von 30 Minuten nach dem Öffnen abschicken.',
    unmatched: 'Bei einigen Versuchen fehlt die Öffnung. Sie gehen nicht in die Zählung ein.',
    unknown_locale: 'Bei einigen Versuchen ist die Sprache unbekannt.',
    truncated:
      'Gezeigt werden die 30 meistgeöffneten Kombinationen aus Formular, Version und Sprache.',
    legacy: 'Dieses Archiv fasst Sprachen zusammen. Abschlussraten je Sprache fehlen.',
    changed:
      'Das Formular hat sich seit dem Bericht geändert. Sie bearbeiten die aktuelle Version.',
  },
  es: {
    abandoned: 'Abandonos',
    incomplete: 'Datos incompletos',
    unpaired: 'Intentos sin apertura registrada',
    missing: 'No se registraron eventos de formularios. Se desconoce la conversión.',
    pending:
      'Algunos visitantes aún pueden enviar el formulario en los 30 minutos siguientes a su apertura.',
    unmatched: 'Se excluyeron del recuento los intentos sin apertura registrada.',
    unknown_locale: 'Se desconoce el idioma de algunos intentos.',
    truncated:
      'Solo se muestran las 30 combinaciones de formulario, versión e idioma con más aperturas.',
    legacy: 'Este archivo agrupa los idiomas. Se desconoce la conversión por idioma.',
    changed: 'El formulario ha cambiado desde el informe. Estás editando la versión actual.',
  },
  fr: {
    abandoned: 'Abandons',
    incomplete: 'Données incomplètes',
    unpaired: 'Tentatives sans ouverture enregistrée',
    missing: 'Aucun événement de formulaire enregistré. Le taux de conversion est inconnu.',
    pending:
      'Certains visiteurs peuvent encore envoyer le formulaire dans les 30 minutes suivant son ouverture.',
    unmatched: 'Les tentatives sans ouverture enregistrée sont exclues du décompte.',
    unknown_locale: 'La langue de certaines tentatives est inconnue.',
    truncated:
      'Seules les 30 combinaisons de formulaire, de version et de langue les plus ouvertes sont affichées.',
    legacy: 'Cette archive regroupe les langues. Le taux de conversion par langue est inconnu.',
    changed: 'Le formulaire a changé depuis le rapport. Vous modifiez la version actuelle.',
  },
  pt: {
    abandoned: 'Abandonos',
    incomplete: 'Dados incompletos',
    unpaired: 'Tentativas sem registro de abertura',
    missing: 'Nenhum evento de formulário foi registrado. A conversão é desconhecida.',
    pending: 'Alguns visitantes ainda podem enviar o formulário em até 30 minutos após a abertura.',
    unmatched: 'As tentativas sem registro de abertura foram excluídas da contagem.',
    unknown_locale: 'O idioma de algumas tentativas é desconhecido.',
    truncated:
      'São exibidas apenas as 30 combinações de formulário, versão e idioma com mais aberturas.',
    legacy: 'Este arquivo agrupa os idiomas. A conversão por idioma é desconhecida.',
    changed: 'O formulário mudou desde o relatório. Você está editando a versão atual.',
  },
  zh: {
    abandoned: '放弃',
    incomplete: '数据不完整',
    unpaired: '缺少打开记录的尝试',
    missing: '未记录到任何表单事件，转化率未知。',
    pending: '部分访客仍可在打开表单后的 30 分钟内提交。',
    unmatched: '部分尝试缺少打开记录，已从统计中排除。',
    unknown_locale: '部分尝试的语言未知。',
    truncated: '仅显示打开次数最多的 30 个表单、版本和语言组合。',
    legacy: '此存档合并了不同语言的数据，无法按语言查看转化率。',
    changed: '报告生成后表单已有更改。您正在编辑当前版本。',
  },
  ja: {
    abandoned: '離脱',
    incomplete: 'データが不完全です',
    unpaired: '表示記録のない試行',
    missing: 'フォームのイベント記録がないため、送信率は不明です。',
    pending: '表示から30分以内で、まだ送信できる訪問者がいます。',
    unmatched: '表示記録がない試行は集計から除外しました。',
    unknown_locale: '言語が不明な試行があります。',
    truncated: 'フォーム・バージョン・言語の組み合わせを表示回数の多い順に30件まで表示します。',
    legacy: 'このアーカイブは全言語の合計です。言語別の送信率は不明です。',
    changed: 'レポート作成後にフォームが変更されました。現在のバージョンを編集しています。',
  },
  hi: {
    abandoned: 'अधूरे छोड़े',
    incomplete: 'अधूरा डेटा',
    unpaired: 'खोलने का रिकॉर्ड न मिलने वाले प्रयास',
    missing: 'फ़ॉर्म की कोई गतिविधि दर्ज नहीं हुई। रूपांतरण दर अज्ञात है।',
    pending: 'कुछ आगंतुक अभी भी फ़ॉर्म खोलने के 30 मिनट के भीतर उसे भेज सकते हैं।',
    unmatched:
      'जिन प्रयासों में फ़ॉर्म खोलने का रिकॉर्ड नहीं मिला उन्हें गिनती से हटा दिया गया है।',
    unknown_locale: 'कुछ प्रयासों की भाषा अज्ञात है।',
    truncated: 'फ़ॉर्म, संस्करण और भाषा के सबसे ज़्यादा खोले गए 30 संयोजन ही दिखाए गए हैं।',
    legacy: 'इस संग्रह में सभी भाषाओं के आँकड़े एक साथ हैं। हर भाषा की रूपांतरण दर अज्ञात है।',
    changed: 'रिपोर्ट के बाद फ़ॉर्म बदल गया है। आप मौजूदा संस्करण संपादित कर रहे हैं।',
  },
  ar: {
    abandoned: 'حالات ترك النموذج',
    incomplete: 'بيانات غير مكتملة',
    unpaired: 'محاولات بلا سجل فتح',
    missing: 'لم تُسجّل أي أحداث للنماذج. معدّل التحويل غير معروف.',
    pending: 'ما زال بإمكان بعض الزوّار الإرسال خلال 30 دقيقة من فتح النموذج.',
    unmatched: 'استُبعدت من العدّ المحاولات التي لا يتوفر لها سجل فتح.',
    unknown_locale: 'لغة بعض المحاولات غير معروفة.',
    truncated: 'تظهر فقط المجموعات الثلاثون الأكثر فتحًا حسب النموذج والإصدار واللغة.',
    legacy: 'يجمع هذا الأرشيف اللغات معًا. معدّل التحويل لكل لغة غير معروف.',
    changed: 'تغيّر النموذج منذ إعداد التقرير. أنت تعدّل الإصدار الحالي.',
  },
};

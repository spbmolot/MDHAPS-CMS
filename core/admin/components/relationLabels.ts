import type { LocaleCode } from '@/lib/i18n';

export const relationLabels = {
  en: {
    find: 'Find by title',
    retry: 'Try again',
    forms: 'This option disappears from these forms',
    blocked: 'Forms left without a required choice',
    translations: 'These translations will be deleted',
  },
  ru: {
    find: 'Найти по названию',
    retry: 'Повторить',
    forms: 'Вариант исчезнет из форм',
    blocked: 'Формы без вариантов для обязательного поля',
    translations: 'Будут удалены переводы',
  },
  de: {
    find: 'Nach Titel suchen',
    retry: 'Erneut versuchen',
    forms: 'Diese Option entfällt in folgenden Formularen',
    blocked: 'Formulare ohne Auswahl im Pflichtfeld',
    translations: 'Diese Übersetzungen werden gelöscht',
  },
  fr: {
    find: 'Rechercher par titre',
    retry: 'Réessayer',
    forms: 'Cette option disparaîtra de ces formulaires',
    blocked: 'Formulaires sans choix pour un champ obligatoire',
    translations: 'Ces traductions seront supprimées',
  },
  pt: {
    find: 'Buscar por título',
    retry: 'Tentar de novo',
    forms: 'Esta opção vai desaparecer destes formulários',
    blocked: 'Formulários sem opções em um campo obrigatório',
    translations: 'Estas traduções serão excluídas',
  },
  es: {
    find: 'Buscar por título',
    retry: 'Reintentar',
    forms: 'La opción desaparecerá de estos formularios',
    blocked: 'Formularios sin opciones para un campo obligatorio',
    translations: 'Se eliminarán estas traducciones',
  },
  ar: {
    find: 'البحث بالعنوان',
    retry: 'إعادة المحاولة',
    forms: 'سيختفي هذا الخيار من هذه النماذج',
    blocked: 'نماذج لن يبقى فيها خيار لحقل إلزامي',
    translations: 'سيتم حذف هذه الترجمات',
  },
  zh: {
    find: '按标题查找',
    retry: '重试',
    forms: '以下表单将不再提供此选项',
    blocked: '必填字段将无选项的表单',
    translations: '以下译文将被删除',
  },
  ja: {
    find: 'タイトルで検索',
    retry: '再試行',
    forms: 'この選択肢が表示されなくなるフォーム',
    blocked: '必須項目の選択肢がなくなるフォーム',
    translations: '削除される翻訳',
  },
  hi: {
    find: 'शीर्षक से खोजें',
    retry: 'फिर कोशिश करें',
    forms: 'इन फ़ॉर्म से यह विकल्प हट जाएगा',
    blocked: 'जिन फ़ॉर्म के ज़रूरी फ़ील्ड में कोई विकल्प नहीं बचेगा',
    translations: 'ये अनुवाद हट जाएँगे',
  },
} satisfies Record<LocaleCode, Record<string, string>>;

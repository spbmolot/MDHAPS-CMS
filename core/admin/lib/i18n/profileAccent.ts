import type { LocaleCode } from './index';

type AccentLabels = {
  title: string;
  hint: string;
  theme: string;
  light: string;
  dark: string;
  color: string;
  saved: string;
  guest: string;
  error: string;
  retry: string;
};

export const profileAccentLabels: Record<LocaleCode, AccentLabels> = {
  en: {
    title: 'Personal preferences',
    hint: 'These settings apply to your view of the site and admin panel.',
    theme: 'Theme',
    light: 'Light',
    dark: 'Dark',
    color: 'Accent color',
    saved: 'Saved to profile',
    guest: 'Only in this browser',
    error: 'Could not sync your preferences.',
    retry: 'Retry',
  },
  ru: {
    title: 'Личные настройки',
    hint: 'Тема, язык и цвет меняются на сайте и в панели управления только для вас.',
    theme: 'Тема',
    light: 'Светлая',
    dark: 'Тёмная',
    color: 'Акцентный цвет',
    saved: 'Сохранено в профиле',
    guest: 'Только в этом браузере',
    error: 'Не удалось синхронизировать настройки.',
    retry: 'Повторить',
  },
  zh: {
    title: '个人偏好',
    hint: '这些设置仅对您在网站和管理面板中的视图生效。',
    theme: '主题',
    light: '浅色',
    dark: '深色',
    color: '强调色',
    saved: '已保存到个人资料',
    guest: '仅此浏览器',
    error: '无法同步偏好设置。',
    retry: '重试',
  },
  es: {
    title: 'Preferencias personales',
    hint: 'Estos ajustes se aplican solo a tu vista del sitio y del panel de administración.',
    theme: 'Tema',
    light: 'Claro',
    dark: 'Oscuro',
    color: 'Color de acento',
    saved: 'Guardado en el perfil',
    guest: 'Solo en este navegador',
    error: 'No se pudieron sincronizar las preferencias.',
    retry: 'Reintentar',
  },
  fr: {
    title: 'Préférences personnelles',
    hint: 'Ces réglages concernent uniquement votre affichage du site et du panneau d’administration.',
    theme: 'Thème',
    light: 'Clair',
    dark: 'Sombre',
    color: 'Couleur d’accent',
    saved: 'Préférences enregistrées',
    guest: 'Uniquement dans ce navigateur',
    error: 'Impossible de synchroniser vos préférences.',
    retry: 'Réessayer',
  },
  de: {
    title: 'Persönliche Einstellungen',
    hint: 'Diese Einstellungen gelten nur für Ihre Ansicht der Website und des Adminbereichs.',
    theme: 'Design',
    light: 'Hell',
    dark: 'Dunkel',
    color: 'Akzentfarbe',
    saved: 'Im Profil gespeichert',
    guest: 'Nur in diesem Browser',
    error: 'Ihre Einstellungen konnten nicht synchronisiert werden.',
    retry: 'Erneut versuchen',
  },
  pt: {
    title: 'Preferências pessoais',
    hint: 'Estas opções se aplicam apenas à sua visualização do site e do painel de administração.',
    theme: 'Tema',
    light: 'Claro',
    dark: 'Escuro',
    color: 'Cor de destaque',
    saved: 'Preferências salvas no perfil',
    guest: 'Somente neste navegador',
    error: 'Não foi possível sincronizar suas preferências.',
    retry: 'Tentar novamente',
  },
  ja: {
    title: '個人設定',
    hint: 'サイトと管理画面の表示が自分のアカウントでのみ変わります。',
    theme: 'テーマ',
    light: 'ライト',
    dark: 'ダーク',
    color: 'アクセントカラー',
    saved: 'プロフィールに保存しました',
    guest: 'このブラウザのみ',
    error: '設定を同期できませんでした。',
    retry: '再試行',
  },
  ar: {
    title: 'التفضيلات الشخصية',
    hint: 'تنطبق هذه الإعدادات على طريقة عرض الموقع ولوحة التحكم لديك فقط.',
    theme: 'المظهر',
    light: 'فاتح',
    dark: 'داكن',
    color: 'لون التمييز',
    saved: 'تم الحفظ في الملف الشخصي',
    guest: 'في هذا المتصفح فقط',
    error: 'تعذرت مزامنة التفضيلات.',
    retry: 'إعادة المحاولة',
  },
  hi: {
    title: 'व्यक्तिगत सेटिंग',
    hint: 'ये सेटिंग सिर्फ़ आपके लिए साइट और एडमिन पैनल का रूप बदलती हैं।',
    theme: 'थीम',
    light: 'लाइट',
    dark: 'डार्क',
    color: 'एक्सेंट रंग',
    saved: 'प्रोफ़ाइल में सहेजा गया',
    guest: 'सिर्फ़ इस ब्राउज़र में',
    error: 'सेटिंग सिंक नहीं हो सकीं।',
    retry: 'फिर कोशिश करें',
  },
};

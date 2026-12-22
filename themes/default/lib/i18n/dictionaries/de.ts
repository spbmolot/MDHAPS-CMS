import type { Dictionary } from './en';

const de: Dictionary = {
  skipLink: 'Zum Inhalt springen',

  site: {
    metaDescription: 'Modernes Headless-CMS mit Next.js',
  },

  comments: {
    title: 'Kommentare',
    name: 'Ihr Name',
    body: 'Kommentar',
    submit: 'Zur Prüfung senden',
    review: 'Kommentare erscheinen nach Freigabe.',
    sent: 'Danke. Ihr Kommentar wird geprüft.',
    error: 'Senden fehlgeschlagen. Bitte erneut versuchen.',
    more: 'Weitere Kommentare',
  },
  nav: {
    ariaMain: 'Hauptnavigation',
    blog: 'Blog',
    about: 'Über uns',
    menu: 'Menü',
    closeMenu: 'Menü schließen',
  },

  header: {
    preferencesError: 'Einstellungen konnten nicht gespeichert werden.',
    searchPlaceholder: 'Suchen…',
    searchAriaLabel: 'Suchen',
    language: 'Sprache',
  },

  themeToggle: {
    toggle: 'Farbschema wechseln',
    toLight: 'Zum hellen Schema wechseln',
    toDark: 'Zum dunklen Schema wechseln',
  },

  footer: {
    description:
      'Ein modernes Headless-CMS: Inhalte werden im Admin-Bereich verwaltet und hier mit serverseitigem Rendering von Next.js ausgegeben.',
    navigate: 'Navigation',
    ariaLabel: 'Fußzeile',
    blog: 'Blog',
    about: 'Über uns',
    search: 'Suche',
    ariaSocial: 'Soziale Netzwerke',
    social: 'Soziale Netzwerke',
    copyright: '© {year} MDHAPS CMS. Alle Rechte vorbehalten.',
  },

  home: {
    badge: 'Modernes Headless-CMS',
    titlePrefix: 'Willkommen bei ',
    titleBrand: 'MDHAPS CMS',
    titleSuffix: '',
    tagline:
      'Erstellen und verwalten Sie Ihre Inhalte mit Leichtigkeit — schnell für Leser, komfortabel für Redakteure',
    viewBlog: 'Zum Blog',
    adminPanel: 'Admin-Bereich',
    latestPosts: 'Neueste Beiträge',
    latestPostsSub: 'Frische Artikel aus dem Blog',
    viewAllPosts: 'Alle Beiträge ansehen',
    featuresTitle: 'Funktionen',
    featuresSub: 'Alles, was Sie von einem modernen CMS erwarten',
    features: [
      {
        title: 'Schnell',
        text: 'Serverseitiges Rendering mit Next.js App Router für optimale Performance',
      },
      {
        title: 'Erweiterbar',
        text: 'Plugin-System für individuelle Funktionalität',
      },
      {
        title: 'Anpassbar',
        text: 'Erstellen Sie eigene Themes oder nutzen Sie das Standard-Theme',
      },
    ],
  },

  blog: {
    title: 'Blog',
    subtitle: 'Neueste Artikel und Neuigkeiten',
    metaTitle: 'Blog',
    metaDescription: 'Neueste Artikel und Neuigkeiten',
    postsTagged: 'Beiträge mit Schlagwort',
    clear: 'Zurücksetzen',
    clearTagAria: 'Schlagwort-Filter zurücksetzen',
    errorTitle: 'Inhalte sind vorübergehend nicht verfügbar',
    errorText: 'Bitte versuchen Sie es in Kürze erneut.',
    tryAgain: 'Erneut versuchen',
    goHome: 'Zur Startseite',
    emptyTagTitle: 'Noch keine Beiträge mit dem Schlagwort „{tag}“',
    emptyTagText: 'Versuchen Sie ein anderes Schlagwort oder stöbern Sie in allen Beiträgen.',
    viewAllPosts: 'Alle Beiträge ansehen',
    emptyTitle: 'Noch keine Beiträge',
    emptyText:
      'Der Blog ist im Moment leer. Veröffentlichen Sie Ihren ersten Beitrag im Admin-Bereich, und er erscheint hier.',
    goToAdmin: 'Zum Admin-Bereich',
  },

  pagination: {
    ariaLabel: 'Seitennavigation',
    pageOf: 'Seite {page} von {pages}',
    previous: 'Zurück',
    next: 'Weiter',
    prevAria: 'Zur vorherigen Seite',
    nextAria: 'Zur nächsten Seite',
    pageAria: 'Seite {page}',
    pageCurrentAria: 'Seite {page}, aktuelle Seite',
  },

  post: {
    backToBlog: 'Zurück zum Blog',
    minRead: '{minutes} Min. Lesezeit',
    previousPost: 'Vorheriger Beitrag',
    nextPost: 'Nächster Beitrag',
    morePosts: 'Weitere Beiträge',
    relatedPosts: 'Ähnliche Beiträge',
  },

  postCard: {
    anonymous: 'Anonym',
    noExcerpt: 'Keine Zusammenfassung verfügbar',
    draft: 'Entwurf',
  },

  preview: {
    unsupported: 'Das Theme kann diesen Block nicht anzeigen',
    badge: 'Vorschau',
    title: 'Inhaltsvorschau',
    notice:
      'Sie sehen die zuletzt gespeicherte Version. Diese Seite wird nicht indexiert und ist nur über einen Vorschau-Link sichtbar.',
  },

  search: {
    metaTitle: 'Suche',
    title: 'Suche',
    subtitle: 'Beiträge nach Titel oder Inhalt finden',
    placeholder: 'Beiträge suchen…',
    inputAriaLabel: 'Beiträge suchen',
    button: 'Suchen',
    unavailable: 'Die Suche ist im Moment nicht verfügbar. Bitte versuchen Sie es später erneut.',
    failed: 'Die Suche ist fehlgeschlagen. Bitte versuchen Sie es später erneut.',
    persistPre: 'Wenn das Problem weiterhin besteht, stöbern Sie im ',
    persistLink: 'Blog',
    persistPost: '.',
    hint: 'Geben Sie oben ein paar Wörter ein und drücken Sie die Eingabetaste — Beiträge werden nach Titel, Zusammenfassung und Inhalt durchsucht.',
    recentPosts: 'Neueste Beiträge',
    nothingFound: 'Nichts gefunden für „{query}“',
    found: 'Gefunden: {total}',
    noMatchTitle: 'Keine Beiträge passen zu dieser Suche. Versuchen Sie:',
    tipShorter: 'kürzere oder allgemeinere Wörter',
    tipSpelling: 'die Rechtschreibung zu prüfen',
    tipSynonyms: 'Synonyme — die Suche findet ganze Wörter',
  },

  about: {
    metaTitle: 'Über uns',
    metaDescription: 'Über diese Website und das MDHAPS CMS, mit dem sie betrieben wird',
    title: 'Über uns',
    subtitle: 'Ein paar Worte zu dieser Website',
    introPre: 'Diese Website wird betrieben mit ',
    introBrand: 'MDHAPS CMS',
    introPost:
      ' — einem modernen Headless-Content-Management-System. Inhalte werden über den Admin-Bereich verwaltet und hier mit serverseitigem Rendering von Next.js ausgegeben — für schnelle Ladezeiten und gutes SEO.',
    findTitle: 'Was Sie hier finden',
    findPre: 'Der ',
    findLink: 'Blog',
    findPost:
      ' sammelt die neuesten Artikel und Neuigkeiten. Nutzen Sie die Suche in der Kopfzeile, um Beiträge schnell nach Titel oder Inhalt zu finden.',
    techTitle: 'Technologie',
    tech1: 'Headless-API mit Inhaltstypen, Medien und Veröffentlichungs-Workflow',
    tech2: 'Serverseitig gerendertes Theme mit inkrementeller statischer Regenerierung',
    tech3: 'Volltextsuche und steckbare Erweiterungen',
    outroPre: 'Ersetzen Sie diese Seite durch Ihre eigene Geschichte: Bearbeiten Sie',
    outroFile: ' app/about/page.tsx ',
    outroPost: 'in Ihrem Theme oder verwalten Sie Inhalte über den Admin-Bereich.',
  },

  notFound: {
    title: 'Seite nicht gefunden',
    text: 'Die gesuchte Seite existiert nicht oder wurde verschoben.',
    backHome: 'Zur Startseite',
  },

  error: {
    title: 'Etwas ist schiefgegangen',
    text: 'Die Seite konnte nicht geladen werden. Das ist oft vorübergehend — eine kleine Störung beim Verbindungsaufbau zum Server — daher hilft ein erneuter Versuch meistens.',
    reference: 'Fehlerreferenz:',
    tryAgain: 'Erneut versuchen',
    goHome: 'Zur Startseite',
  },
};

export default de;

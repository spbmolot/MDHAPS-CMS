import type { Dictionary } from './en';

const fr: Dictionary = {
  skipLink: 'Aller au contenu',

  site: {
    metaDescription: 'CMS headless moderne avec Next.js',
  },

  comments: {
    title: 'Commentaires',
    name: 'Votre nom',
    body: 'Commentaire',
    submit: 'Envoyer pour validation',
    review: 'Les commentaires sont publiés après validation.',
    sent: 'Merci. Votre commentaire est en attente de validation.',
    error: 'Envoi impossible. Veuillez réessayer.',
    more: 'Plus de commentaires',
  },
  nav: {
    ariaMain: 'Navigation principale',
    blog: 'Blog',
    about: 'À propos',
    menu: 'Menu',
    closeMenu: 'Fermer le menu',
  },

  header: {
    preferencesError: 'Impossible d’enregistrer vos préférences.',
    searchPlaceholder: 'Rechercher…',
    searchAriaLabel: 'Rechercher',
    language: 'Langue',
  },

  themeToggle: {
    toggle: 'Changer de thème de couleur',
    toLight: 'Passer au thème clair',
    toDark: 'Passer au thème sombre',
  },

  footer: {
    description:
      'Un CMS headless moderne : le contenu est géré dans le panneau d’administration et affiché ici grâce au rendu côté serveur de Next.js.',
    navigate: 'Navigation',
    ariaLabel: 'Pied de page',
    blog: 'Blog',
    about: 'À propos',
    search: 'Rechercher',
    ariaSocial: 'Réseaux sociaux',
    social: 'Réseaux sociaux',
    copyright: '© {year} MDHAPS CMS. Tous droits réservés.',
  },

  home: {
    badge: 'CMS headless moderne',
    titlePrefix: 'Bienvenue sur ',
    titleBrand: 'MDHAPS CMS',
    titleSuffix: '',
    tagline:
      'Créez et gérez votre contenu en toute simplicité — rapide pour les lecteurs, confortable pour les rédacteurs',
    viewBlog: 'Voir le blog',
    adminPanel: 'Panneau d’administration',
    latestPosts: 'Derniers articles',
    latestPostsSub: 'Articles récents du blog',
    viewAllPosts: 'Voir tous les articles',
    featuresTitle: 'Fonctionnalités',
    featuresSub: 'Tout ce que vous attendez d’un CMS moderne',
    features: [
      {
        title: 'Rapide',
        text: 'Rendu côté serveur avec Next.js App Router pour des performances optimales',
      },
      {
        title: 'Extensible',
        text: 'Système de plugins pour ajouter des fonctionnalités personnalisées',
      },
      {
        title: 'Personnalisable',
        text: 'Créez des thèmes sur mesure ou utilisez celui par défaut',
      },
    ],
  },

  blog: {
    title: 'Blog',
    subtitle: 'Derniers articles et actualités',
    metaTitle: 'Blog',
    metaDescription: 'Derniers articles et actualités',
    postsTagged: 'Articles étiquetés',
    clear: 'Effacer',
    clearTagAria: 'Effacer le filtre par étiquette',
    errorTitle: 'Le contenu est temporairement indisponible',
    errorText: 'Veuillez réessayer dans quelques instants.',
    tryAgain: 'Réessayer',
    goHome: 'Retour à l’accueil',
    emptyTagTitle: 'Aucun article avec l’étiquette « {tag} » pour l’instant',
    emptyTagText: 'Essayez une autre étiquette ou parcourez tous les articles.',
    viewAllPosts: 'Voir tous les articles',
    emptyTitle: 'Aucun article pour l’instant',
    emptyText:
      'Le blog est vide pour le moment. Publiez votre premier article dans le panneau d’administration et il apparaîtra ici.',
    goToAdmin: 'Aller au panneau d’administration',
  },

  pagination: {
    ariaLabel: 'Pagination',
    pageOf: 'Page {page} sur {pages}',
    previous: 'Précédent',
    next: 'Suivant',
    prevAria: 'Aller à la page précédente',
    nextAria: 'Aller à la page suivante',
    pageAria: 'Page {page}',
    pageCurrentAria: 'Page {page}, page actuelle',
  },

  post: {
    backToBlog: 'Retour au blog',
    minRead: '{minutes} min de lecture',
    previousPost: 'Article précédent',
    nextPost: 'Article suivant',
    morePosts: 'Plus d’articles',
    relatedPosts: 'Articles similaires',
  },

  postCard: {
    anonymous: 'Anonyme',
    noExcerpt: 'Aucun extrait disponible',
    draft: 'Brouillon',
  },

  preview: {
    unsupported: 'Ce thème ne peut pas afficher ce bloc',
    badge: 'Aperçu',
    title: 'Aperçu du contenu',
    notice:
      'Vous consultez la dernière version enregistrée. Cette page n’est pas indexée et n’est visible qu’avec un lien d’aperçu.',
  },

  search: {
    metaTitle: 'Rechercher',
    title: 'Rechercher',
    subtitle: 'Trouvez des articles par titre ou contenu',
    placeholder: 'Rechercher des articles…',
    inputAriaLabel: 'Rechercher des articles',
    button: 'Rechercher',
    unavailable: 'La recherche n’est pas disponible pour le moment. Veuillez réessayer plus tard.',
    failed: 'La recherche a échoué. Veuillez réessayer plus tard.',
    persistPre: 'Si le problème persiste, parcourez le ',
    persistLink: 'blog',
    persistPost: '.',
    hint: 'Saisissez quelques mots ci-dessus et appuyez sur Entrée — les articles sont recherchés par titre, extrait et contenu.',
    recentPosts: 'Articles récents',
    nothingFound: 'Aucun résultat pour « {query} »',
    found: 'Résultats : {total}',
    noMatchTitle: 'Aucun article ne correspond à cette recherche. Essayez :',
    tipShorter: 'des mots plus courts ou plus généraux',
    tipSpelling: 'de vérifier l’orthographe',
    tipSynonyms: 'des synonymes — la recherche porte sur des mots entiers',
  },

  about: {
    metaTitle: 'À propos',
    metaDescription: 'À propos de ce site et du CMS MDHAPS sur lequel il fonctionne',
    title: 'À propos',
    subtitle: 'Quelques mots à propos de ce site',
    introPre: 'Ce site est propulsé par ',
    introBrand: 'MDHAPS CMS',
    introPost:
      ', un système de gestion de contenu headless moderne. Le contenu est géré via le panneau d’administration et affiché ici grâce au rendu côté serveur de Next.js, pour des pages rapides et un bon référencement.',
    findTitle: 'Ce que vous pouvez trouver ici',
    findPre: 'Le ',
    findLink: 'blog',
    findPost:
      ' rassemble les derniers articles et actualités. Utilisez la recherche dans l’en-tête pour trouver rapidement des articles par titre ou contenu.',
    techTitle: 'Technologie',
    tech1: 'API headless avec types de contenu, médias et workflow de publication',
    tech2: 'Thème rendu côté serveur avec régénération statique incrémentale',
    tech3: 'Recherche plein texte et extensions enfichables',
    outroPre: 'Remplacez cette page par votre propre histoire : modifiez',
    outroFile: ' app/about/page.tsx ',
    outroPost: 'dans votre thème, ou gérez le contenu via le panneau d’administration.',
  },

  notFound: {
    title: 'Page introuvable',
    text: 'La page que vous recherchez n’existe pas ou a été déplacée.',
    backHome: 'Retour à l’accueil',
  },

  error: {
    title: 'Une erreur est survenue',
    text: 'La page n’a pas pu être chargée. C’est souvent temporaire — une perturbation lors de la connexion au serveur — donc réessayer suffit généralement.',
    reference: 'Référence de l’erreur :',
    tryAgain: 'Réessayer',
    goHome: 'Retour à l’accueil',
  },
};

export default fr;

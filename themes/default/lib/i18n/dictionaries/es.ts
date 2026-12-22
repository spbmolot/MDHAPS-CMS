import type { Dictionary } from './en';

const es: Dictionary = {
  skipLink: 'Ir al contenido',

  site: {
    metaDescription: 'CMS headless moderno con Next.js',
  },

  comments: {
    title: 'Comentarios',
    name: 'Tu nombre',
    body: 'Comentario',
    submit: 'Enviar para revisión',
    review: 'Los comentarios se publican tras su aprobación.',
    sent: 'Gracias. Tu comentario está pendiente de revisión.',
    error: 'No se pudo enviar el comentario. Inténtalo de nuevo.',
    more: 'Ver más comentarios',
  },
  nav: {
    ariaMain: 'Navegación principal',
    blog: 'Blog',
    about: 'Acerca de',
    menu: 'Menú',
    closeMenu: 'Cerrar menú',
  },

  header: {
    preferencesError: 'No se pudieron guardar tus preferencias.',
    searchPlaceholder: 'Buscar…',
    searchAriaLabel: 'Buscar',
    language: 'Idioma',
  },

  themeToggle: {
    toggle: 'Cambiar el tema de color',
    toLight: 'Cambiar al tema claro',
    toDark: 'Cambiar al tema oscuro',
  },

  footer: {
    description:
      'Un CMS headless moderno: el contenido se gestiona en el panel de administración y se muestra aquí con renderizado del lado del servidor de Next.js.',
    navigate: 'Navegación',
    ariaLabel: 'Pie de página',
    blog: 'Blog',
    about: 'Acerca de',
    search: 'Buscar',
    ariaSocial: 'Redes sociales',
    social: 'Redes sociales',
    copyright: '© {year} MDHAPS CMS. Todos los derechos reservados.',
  },

  home: {
    badge: 'CMS headless moderno',
    titlePrefix: 'Bienvenido a ',
    titleBrand: 'MDHAPS CMS',
    titleSuffix: '',
    tagline:
      'Crea y gestiona tu contenido con facilidad: rápido para los lectores, cómodo para los editores',
    viewBlog: 'Ver el blog',
    adminPanel: 'Panel de administración',
    latestPosts: 'Últimas publicaciones',
    latestPostsSub: 'Artículos recientes del blog',
    viewAllPosts: 'Ver todas las publicaciones',
    featuresTitle: 'Características',
    featuresSub: 'Todo lo que esperas de un CMS moderno',
    features: [
      {
        title: 'Rápido',
        text: 'Renderizado del lado del servidor con Next.js App Router para un rendimiento óptimo',
      },
      {
        title: 'Extensible',
        text: 'Sistema de plugins para añadir funcionalidad personalizada',
      },
      {
        title: 'Personalizable',
        text: 'Crea temas personalizados o usa el predeterminado',
      },
    ],
  },

  blog: {
    title: 'Blog',
    subtitle: 'Últimos artículos y novedades',
    metaTitle: 'Blog',
    metaDescription: 'Últimos artículos y novedades',
    postsTagged: 'Publicaciones etiquetadas',
    clear: 'Limpiar',
    clearTagAria: 'Quitar el filtro por etiqueta',
    errorTitle: 'El contenido no está disponible temporalmente',
    errorText: 'Inténtalo de nuevo en unos momentos.',
    tryAgain: 'Intentar de nuevo',
    goHome: 'Ir al inicio',
    emptyTagTitle: 'Aún no hay publicaciones con la etiqueta «{tag}»',
    emptyTagText: 'Prueba con otra etiqueta o explora todas las publicaciones.',
    viewAllPosts: 'Ver todas las publicaciones',
    emptyTitle: 'Aún no hay publicaciones',
    emptyText:
      'El blog está vacío por ahora. Publica tu primer artículo en el panel de administración y aparecerá aquí.',
    goToAdmin: 'Ir al panel de administración',
  },

  pagination: {
    ariaLabel: 'Paginación',
    pageOf: 'Página {page} de {pages}',
    previous: 'Anterior',
    next: 'Siguiente',
    prevAria: 'Ir a la página anterior',
    nextAria: 'Ir a la página siguiente',
    pageAria: 'Página {page}',
    pageCurrentAria: 'Página {page}, página actual',
  },

  post: {
    backToBlog: 'Volver al blog',
    minRead: '{minutes} min de lectura',
    previousPost: 'Publicación anterior',
    nextPost: 'Publicación siguiente',
    morePosts: 'Más publicaciones',
    relatedPosts: 'Publicaciones relacionadas',
  },

  postCard: {
    anonymous: 'Anónimo',
    noExcerpt: 'No hay extracto disponible',
    draft: 'Borrador',
  },

  preview: {
    unsupported: 'El tema no puede mostrar este bloque',
    badge: 'Vista previa',
    title: 'Vista previa del contenido',
    notice:
      'Estás viendo la última versión guardada. Esta página no se indexa y solo es visible con un enlace de vista previa.',
  },

  search: {
    metaTitle: 'Buscar',
    title: 'Buscar',
    subtitle: 'Encuentra publicaciones por título o contenido',
    placeholder: 'Buscar publicaciones…',
    inputAriaLabel: 'Buscar publicaciones',
    button: 'Buscar',
    unavailable: 'La búsqueda no está disponible en este momento. Inténtalo más tarde.',
    failed: 'La búsqueda falló. Inténtalo más tarde.',
    persistPre: 'Si el problema persiste, explora el ',
    persistLink: 'blog',
    persistPost: '.',
    hint: 'Escribe algunas palabras arriba y pulsa Enter: las publicaciones se buscan por título, extracto y contenido.',
    recentPosts: 'Publicaciones recientes',
    nothingFound: 'No se encontró nada para «{query}»',
    found: 'Encontrados: {total}',
    noMatchTitle: 'Ninguna publicación coincide con esta búsqueda. Prueba con:',
    tipShorter: 'palabras más cortas o generales',
    tipSpelling: 'revisar la ortografía',
    tipSynonyms: 'sinónimos: la búsqueda coincide con palabras completas',
  },

  about: {
    metaTitle: 'Acerca de',
    metaDescription: 'Acerca de este sitio y del CMS MDHAPS con el que funciona',
    title: 'Acerca de',
    subtitle: 'Unas palabras sobre este sitio',
    introPre: 'Este sitio funciona con ',
    introBrand: 'MDHAPS CMS',
    introPost:
      ', un moderno sistema de gestión de contenidos headless. El contenido se gestiona a través del panel de administración y se muestra aquí con renderizado del lado del servidor de Next.js para cargas rápidas y un buen SEO.',
    findTitle: 'Qué puedes encontrar aquí',
    findPre: 'El ',
    findLink: 'blog',
    findPost:
      ' reúne los últimos artículos y novedades. Usa la búsqueda del encabezado para encontrar rápidamente publicaciones por título o contenido.',
    techTitle: 'Tecnología',
    tech1: 'API headless con tipos de contenido, medios y flujo de publicación',
    tech2: 'Tema renderizado en el servidor con regeneración estática incremental',
    tech3: 'Búsqueda de texto completo y extensiones conectables',
    outroPre: 'Reemplaza esta página con tu propia historia: edita',
    outroFile: ' app/about/page.tsx ',
    outroPost: 'en tu tema, o gestiona el contenido a través del panel de administración.',
  },

  notFound: {
    title: 'Página no encontrada',
    text: 'La página que buscas no existe o ha sido movida.',
    backHome: 'Volver al inicio',
  },

  error: {
    title: 'Algo salió mal',
    text: 'No se pudo cargar la página. A menudo es algo temporal —un contratiempo al contactar con el servidor—, así que reintentar suele ayudar.',
    reference: 'Referencia del error:',
    tryAgain: 'Intentar de nuevo',
    goHome: 'Ir al inicio',
  },
};

export default es;

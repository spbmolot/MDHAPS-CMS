import type { Dictionary } from './en';

const pt: Dictionary = {
  skipLink: 'Ir para o conteúdo',

  site: {
    metaDescription: 'CMS headless moderno com Next.js',
  },

  comments: {
    title: 'Comentários',
    name: 'Seu nome',
    body: 'Comentário',
    submit: 'Enviar para revisão',
    review: 'Os comentários aparecem após aprovação.',
    sent: 'Obrigado. Seu comentário aguarda revisão.',
    error: 'Não foi possível enviar. Tente novamente.',
    more: 'Mais comentários',
  },
  nav: {
    ariaMain: 'Navegação principal',
    blog: 'Blog',
    about: 'Sobre',
    menu: 'Menu',
    closeMenu: 'Fechar menu',
  },

  header: {
    preferencesError: 'Não foi possível salvar as preferências.',
    searchPlaceholder: 'Pesquisar…',
    searchAriaLabel: 'Pesquisar',
    language: 'Idioma',
  },

  themeToggle: {
    toggle: 'Alternar tema de cores',
    toLight: 'Mudar para o tema claro',
    toDark: 'Mudar para o tema escuro',
  },

  footer: {
    description:
      'Um CMS headless moderno: o conteúdo é gerenciado no painel de administração e renderizado aqui com renderização no servidor do Next.js.',
    navigate: 'Navegação',
    ariaLabel: 'Rodapé',
    blog: 'Blog',
    about: 'Sobre',
    search: 'Pesquisar',
    ariaSocial: 'Redes sociais',
    social: 'Redes sociais',
    copyright: '© {year} MDHAPS CMS. Todos os direitos reservados.',
  },

  home: {
    badge: 'CMS headless moderno',
    titlePrefix: 'Bem-vindo ao ',
    titleBrand: 'MDHAPS CMS',
    titleSuffix: '',
    tagline:
      'Crie e gerencie seu conteúdo com facilidade — rápido para os leitores, confortável para os editores',
    viewBlog: 'Ver o blog',
    adminPanel: 'Painel de administração',
    latestPosts: 'Últimas publicações',
    latestPostsSub: 'Artigos recentes do blog',
    viewAllPosts: 'Ver todas as publicações',
    featuresTitle: 'Recursos',
    featuresSub: 'Tudo o que você espera de um CMS moderno',
    features: [
      {
        title: 'Rápido',
        text: 'Renderização no servidor com Next.js App Router para desempenho ideal',
      },
      {
        title: 'Extensível',
        text: 'Sistema de plugins para adicionar funcionalidades personalizadas',
      },
      {
        title: 'Personalizável',
        text: 'Crie temas personalizados ou use o tema padrão',
      },
    ],
  },

  blog: {
    title: 'Blog',
    subtitle: 'Últimos artigos e novidades',
    metaTitle: 'Blog',
    metaDescription: 'Últimos artigos e novidades',
    postsTagged: 'Publicações com a tag',
    clear: 'Limpar',
    clearTagAria: 'Limpar filtro por tag',
    errorTitle: 'Conteúdo temporariamente indisponível',
    errorText: 'Tente novamente em alguns instantes.',
    tryAgain: 'Tentar novamente',
    goHome: 'Ir para o início',
    emptyTagTitle: 'Ainda não há publicações com a tag “{tag}”',
    emptyTagText: 'Tente outra tag ou navegue por todas as publicações.',
    viewAllPosts: 'Ver todas as publicações',
    emptyTitle: 'Ainda não há publicações',
    emptyText:
      'O blog está vazio por enquanto. Publique seu primeiro artigo no painel de administração e ele aparecerá aqui.',
    goToAdmin: 'Ir para o painel de administração',
  },

  pagination: {
    ariaLabel: 'Paginação',
    pageOf: 'Página {page} de {pages}',
    previous: 'Anterior',
    next: 'Próxima',
    prevAria: 'Ir para a página anterior',
    nextAria: 'Ir para a próxima página',
    pageAria: 'Página {page}',
    pageCurrentAria: 'Página {page}, página atual',
  },

  post: {
    backToBlog: 'Voltar ao blog',
    minRead: '{minutes} min de leitura',
    previousPost: 'Publicação anterior',
    nextPost: 'Próxima publicação',
    morePosts: 'Mais publicações',
    relatedPosts: 'Publicações relacionadas',
  },

  postCard: {
    anonymous: 'Anônimo',
    noExcerpt: 'Resumo não disponível',
    draft: 'Rascunho',
  },

  preview: {
    unsupported: 'O tema não pode exibir este bloco',
    badge: 'Pré-visualização',
    title: 'Pré-visualização do conteúdo',
    notice:
      'Você está vendo a versão salva mais recente. Esta página não é indexada e só fica visível com um link de pré-visualização.',
  },

  search: {
    metaTitle: 'Pesquisar',
    title: 'Pesquisar',
    subtitle: 'Encontre publicações por título ou conteúdo',
    placeholder: 'Pesquisar publicações…',
    inputAriaLabel: 'Pesquisar publicações',
    button: 'Pesquisar',
    unavailable: 'A pesquisa não está disponível no momento. Tente novamente mais tarde.',
    failed: 'A pesquisa falhou. Tente novamente mais tarde.',
    persistPre: 'Se o problema persistir, navegue pelo ',
    persistLink: 'blog',
    persistPost: '.',
    hint: 'Digite algumas palavras acima e pressione Enter — as publicações são encontradas por título, resumo e conteúdo.',
    recentPosts: 'Publicações recentes',
    nothingFound: 'Nada encontrado para “{query}”',
    found: 'Encontrados: {total}',
    noMatchTitle: 'Nenhuma publicação corresponde a esta pesquisa. Tente:',
    tipShorter: 'palavras mais curtas ou mais gerais',
    tipSpelling: 'verificar a ortografia',
    tipSynonyms: 'sinônimos — a pesquisa corresponde a palavras inteiras',
  },

  about: {
    metaTitle: 'Sobre',
    metaDescription: 'Sobre este site e o MDHAPS CMS com o qual ele funciona',
    title: 'Sobre',
    subtitle: 'Algumas palavras sobre este site',
    introPre: 'Este site é movido pelo ',
    introBrand: 'MDHAPS CMS',
    introPost:
      ' — um sistema moderno de gerenciamento de conteúdo headless. O conteúdo é gerenciado pelo painel de administração e renderizado aqui com renderização no servidor do Next.js, para carregamento rápido e bom SEO.',
    findTitle: 'O que você pode encontrar aqui',
    findPre: 'O ',
    findLink: 'blog',
    findPost:
      ' reúne os últimos artigos e novidades. Use a pesquisa no cabeçalho para encontrar rapidamente publicações por título ou conteúdo.',
    techTitle: 'Tecnologia',
    tech1: 'API headless com tipos de conteúdo, mídia e fluxo de publicação',
    tech2: 'Tema renderizado no servidor com regeneração estática incremental',
    tech3: 'Pesquisa de texto completo e extensões plugáveis',
    outroPre: 'Substitua esta página pela sua própria história: edite',
    outroFile: ' app/about/page.tsx ',
    outroPost: 'no seu tema, ou gerencie o conteúdo pelo painel de administração.',
  },

  notFound: {
    title: 'Página não encontrada',
    text: 'A página que você procura não existe ou foi movida.',
    backHome: 'Voltar ao início',
  },

  error: {
    title: 'Algo deu errado',
    text: 'A página não pôde ser carregada. Muitas vezes é algo temporário — uma falha ao alcançar o servidor —, então tentar novamente costuma resolver.',
    reference: 'Referência do erro:',
    tryAgain: 'Tentar novamente',
    goHome: 'Ir para o início',
  },
};

export default pt;

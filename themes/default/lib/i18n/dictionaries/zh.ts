import type { Dictionary } from './en';

const zh: Dictionary = {
  skipLink: '跳转到主要内容',

  site: {
    metaDescription: '基于 Next.js 的现代化无头 CMS',
  },

  comments: {
    title: '评论',
    name: '您的姓名',
    body: '评论内容',
    submit: '提交审核',
    review: '评论通过审核后显示。',
    sent: '感谢您的评论，正在等待审核。',
    error: '提交失败，请重试。',
    more: '显示更多评论',
  },
  nav: {
    ariaMain: '主导航',
    blog: '博客',
    about: '关于',
    menu: '菜单',
    closeMenu: '关闭菜单',
  },

  header: {
    preferencesError: '无法保存您的偏好设置。',
    searchPlaceholder: '搜索…',
    searchAriaLabel: '搜索',
    language: '语言',
  },

  themeToggle: {
    toggle: '切换颜色主题',
    toLight: '切换到浅色主题',
    toDark: '切换到深色主题',
  },

  footer: {
    description:
      '一个现代化的无头 CMS：内容在管理后台中管理，并通过 Next.js 服务端渲染呈现在这里。',
    navigate: '导航',
    ariaLabel: '页脚',
    blog: '博客',
    about: '关于',
    search: '搜索',
    ariaSocial: '社交媒体',
    social: '社交媒体',
    copyright: '© {year} MDHAPS CMS。保留所有权利。',
  },

  home: {
    badge: '现代化无头 CMS',
    titlePrefix: '欢迎使用 ',
    titleBrand: 'MDHAPS CMS',
    titleSuffix: '',
    tagline: '轻松创建和管理您的内容——读者访问更快，编辑工作更舒适',
    viewBlog: '查看博客',
    adminPanel: '管理后台',
    latestPosts: '最新文章',
    latestPostsSub: '博客新鲜文章',
    viewAllPosts: '查看全部文章',
    featuresTitle: '功能特性',
    featuresSub: '现代 CMS 应有的一切',
    features: [
      {
        title: '快速',
        text: '基于 Next.js App Router 的服务端渲染，带来最佳性能',
      },
      {
        title: '可扩展',
        text: '插件系统，轻松添加自定义功能',
      },
      {
        title: '可定制主题',
        text: '创建自定义主题，或使用默认主题',
      },
    ],
  },

  blog: {
    title: '博客',
    subtitle: '最新文章与动态',
    metaTitle: '博客',
    metaDescription: '最新文章与动态',
    postsTagged: '带有标签的文章',
    clear: '清除',
    clearTagAria: '清除标签筛选',
    errorTitle: '内容暂时不可用',
    errorText: '请稍后再试。',
    tryAgain: '重试',
    goHome: '返回首页',
    emptyTagTitle: '暂无标签为“{tag}”的文章',
    emptyTagText: '试试其他标签，或浏览全部文章。',
    viewAllPosts: '查看全部文章',
    emptyTitle: '暂无文章',
    emptyText: '博客目前是空的。在管理后台发布第一篇文章后，它会显示在这里。',
    goToAdmin: '前往管理后台',
  },

  pagination: {
    ariaLabel: '分页',
    pageOf: '第 {page} 页，共 {pages} 页',
    previous: '上一页',
    next: '下一页',
    prevAria: '前往上一页',
    nextAria: '前往下一页',
    pageAria: '第 {page} 页',
    pageCurrentAria: '第 {page} 页，当前页',
  },

  post: {
    backToBlog: '返回博客',
    minRead: '阅读约需 {minutes} 分钟',
    previousPost: '上一篇',
    nextPost: '下一篇',
    morePosts: '更多文章',
    relatedPosts: '相关文章',
  },

  postCard: {
    anonymous: '匿名',
    noExcerpt: '暂无摘要',
    draft: '草稿',
  },

  preview: {
    unsupported: '此主题无法显示这个区块',
    badge: '预览',
    title: '内容预览',
    notice: '您正在查看最近保存的版本。此页面不会被索引，只能通过预览链接访问。',
  },

  search: {
    metaTitle: '搜索',
    title: '搜索',
    subtitle: '按标题或内容查找文章',
    placeholder: '搜索文章…',
    inputAriaLabel: '搜索文章',
    button: '搜索',
    unavailable: '搜索暂时不可用，请稍后再试。',
    failed: '搜索失败，请稍后再试。',
    persistPre: '如果问题持续存在，请浏览',
    persistLink: '博客',
    persistPost: '。',
    hint: '在上方输入几个关键词并按回车——将按标题、摘要和内容匹配文章。',
    recentPosts: '最近文章',
    nothingFound: '未找到与“{query}”相关的内容',
    found: '找到：{total}',
    noMatchTitle: '没有与此查询匹配的文章。请尝试：',
    tipShorter: '更短或更宽泛的词语',
    tipSpelling: '检查拼写',
    tipSynonyms: '同义词——搜索按完整单词匹配',
  },

  about: {
    metaTitle: '关于',
    metaDescription: '关于本网站及其运行的 MDHAPS CMS',
    title: '关于',
    subtitle: '关于本网站的简单介绍',
    introPre: '本网站由 ',
    introBrand: 'MDHAPS CMS',
    introPost:
      ' 驱动——一个现代化的无头内容管理系统。内容通过管理后台管理，并通过 Next.js 服务端渲染呈现在这里，以实现快速加载和良好的 SEO。',
    findTitle: '您可以在这里找到什么',
    findPre: '',
    findLink: '博客',
    findPost: '汇集了最新的文章和动态。使用页头的搜索功能，可按标题或内容快速查找文章。',
    techTitle: '技术',
    tech1: '无头 API，支持内容类型、媒体与发布工作流',
    tech2: '服务端渲染主题，支持增量静态再生成',
    tech3: '全文搜索与可插拔扩展',
    outroPre: '用您自己的故事替换此页面：编辑主题中的',
    outroFile: ' app/about/page.tsx ',
    outroPost: '，或通过管理后台管理内容。',
  },

  notFound: {
    title: '页面未找到',
    text: '您要查找的页面不存在或已被移动。',
    backHome: '返回首页',
  },

  error: {
    title: '出错了',
    text: '页面无法加载。这通常是暂时性的——连接服务器时出现小故障——重试通常可以解决问题。',
    reference: '错误编号：',
    tryAgain: '重试',
    goHome: '返回首页',
  },
};

export default zh;

/**
 * English UI strings — the source of completeness. Every other dictionary
 * must provide exactly this shape (type-checked against `Dictionary`).
 *
 * Placeholders use single braces: 'Found: {total}'. Fill them with the
 * `format` helper from lib/i18n/format.ts. Curly quotes “” are part of the
 * copy — keep them in translations where the language uses them.
 */
const en = {
  skipLink: 'Skip to content',

  site: {
    metaDescription: 'Modern Headless CMS with Next.js',
  },

  comments: {
    title: 'Comments',
    name: 'Your name',
    body: 'Comment',
    submit: 'Send for review',
    review: 'Comments appear after approval.',
    sent: 'Thank you. Your comment is awaiting review.',
    error: 'Could not send your comment. Try again.',
    more: 'Show more comments',
  },
  nav: {
    ariaMain: 'Main',
    blog: 'Blog',
    about: 'About',
    menu: 'Menu',
    closeMenu: 'Close menu',
  },

  header: {
    preferencesError: 'Could not save your preferences.',
    searchPlaceholder: 'Search…',
    searchAriaLabel: 'Search',
    language: 'Language',
  },

  themeToggle: {
    toggle: 'Toggle color theme',
    toLight: 'Switch to light theme',
    toDark: 'Switch to dark theme',
  },

  footer: {
    description:
      'Published with MDHAPS. Browse the archives, find answers and join the discussion.',
    navigate: 'Navigate',
    ariaLabel: 'Footer',
    blog: 'Blog',
    about: 'About',
    search: 'Search',
    ariaSocial: 'Social media',
    social: 'Social',
    copyright: '© {year} MDHAPS CMS. All rights reserved.',
  },

  home: {
    badge: 'For writers and editors',
    titlePrefix: '',
    titleBrand: 'MDHAPS',
    titleSuffix: ' Journal',
    tagline:
      'How to choose a cover, review a draft with your team and publish a story in multiple languages.',
    viewBlog: 'Read the blog',
    adminPanel: 'Admin Panel',
    latestPosts: 'Latest posts',
    latestPostsSub: 'Fresh articles from the blog',
    viewAllPosts: 'All posts',
    featuresTitle: 'Inside MDHAPS',
    featuresSub: 'Everything you expect from a modern CMS',
    features: [
      {
        title: 'Page delivery',
        text: 'Next.js prepares pages ahead of time and refreshes them after publication.',
      },
      {
        title: 'Plugins',
        text: 'Connect your editing tools to check copy or process images.',
      },
      {
        title: 'Page design',
        text: 'Build pages with reusable sections from your library.',
      },
    ],
  },

  blog: {
    title: 'Blog',
    subtitle: 'Stories and notes from the editors',
    metaTitle: 'Blog',
    metaDescription: 'Latest articles and updates',
    postsTagged: 'Posts tagged',
    clear: 'Clear',
    clearTagAria: 'Clear tag filter',
    errorTitle: 'Content is temporarily unavailable',
    errorText: 'Please try again in a little while.',
    tryAgain: 'Try again',
    goHome: 'Go to home',
    emptyTagTitle: 'No posts tagged “{tag}” yet',
    emptyTagText: 'Try a different tag or browse all posts instead.',
    viewAllPosts: 'View all posts',
    emptyTitle: 'No posts yet',
    emptyText:
      'The blog is empty for now. Publish your first post in the admin panel and it will show up here.',
    goToAdmin: 'Go to admin panel',
  },

  pagination: {
    ariaLabel: 'Pagination',
    pageOf: 'Page {page} of {pages}',
    previous: 'Previous',
    next: 'Next',
    prevAria: 'Go to previous page',
    nextAria: 'Go to next page',
    pageAria: 'Page {page}',
    pageCurrentAria: 'Page {page}, current page',
  },

  post: {
    backToBlog: 'Back to blog',
    minRead: '{minutes} min read',
    previousPost: 'Previous post',
    nextPost: 'Next post',
    morePosts: 'More posts',
    relatedPosts: 'Related posts',
  },

  postCard: {
    anonymous: 'Anonymous',
    noExcerpt: 'No excerpt available',
    draft: 'Draft',
  },

  preview: {
    unsupported: 'This theme cannot display this block',
    badge: 'Preview',
    title: 'Content preview',
    notice:
      'You are viewing the latest saved version. This page is not indexed and is only visible with a preview link.',
  },

  search: {
    metaTitle: 'Search',
    title: 'Search',
    subtitle: 'Find posts by title or content',
    placeholder: 'Search posts…',
    inputAriaLabel: 'Search posts',
    button: 'Search',
    unavailable: 'Search is not available right now. Please try again later.',
    failed: 'Search failed. Please try again later.',
    persistPre: 'If the problem persists, browse the ',
    persistLink: 'blog',
    persistPost: ' instead.',
    hint: 'Type a few words above and press Enter — posts are matched by title, excerpt and content.',
    recentPosts: 'Recent posts',
    nothingFound: 'Nothing found for “{query}”',
    found: 'Found: {total}',
    noMatchTitle: 'No posts match this query. Try:',
    tipShorter: 'shorter or more general words',
    tipSpelling: 'checking the spelling',
    tipSynonyms: 'synonyms — the search matches whole words',
  },

  about: {
    metaTitle: 'About',
    metaDescription: 'About this site and the MDHAPS CMS it runs on',
    title: 'About',
    subtitle: 'How the journal works and where to find stories',
    introPre: 'We publish the journal with ',
    introBrand: 'MDHAPS CMS',
    introPost:
      '. Writers prepare drafts, editors review the copy and translations, then the team schedules publication.',
    findTitle: 'What you can find here',
    findPre: 'The ',
    findLink: 'blog',
    findPost:
      ' collects the latest articles and updates. Use the search in the header to quickly find posts by title or content.',
    techTitle: 'Technology',
    tech1: 'Headless API with content types, media and publishing workflow',
    tech2: 'Pages prepared in advance and updated on the server',
    tech3: 'Full-text search and pluggable extensions',
    outroPre: 'To tell your story here, edit',
    outroFile: 'app/[locale]/about/page.tsx',
    outroPost: 'in your theme.',
  },

  notFound: {
    title: 'Page not found',
    text: 'The page you are looking for does not exist or has been moved.',
    backHome: 'Back to home',
  },

  error: {
    title: 'Something went wrong',
    text: 'The page could not be loaded. This is often temporary — a hiccup while reaching the server — so trying again usually helps.',
    reference: 'Error reference:',
    tryAgain: 'Try again',
    goHome: 'Go to home',
  },
};

export type Dictionary = typeof en;

export default en;

import 'server-only'

/**
 * Cache configuration for different data types
 *
 * Define TTL and tags for consistent caching across the app
 */

export const CACHE_TAGS = {
  // Global tags
  ALL_CONTENT: 'content',
  ALL_MEDIA: 'media',
  ALL_USERS: 'users',

  // Content tags
  content: (id: string) => `content:${id}`,
  contentType: (type: string) => `content-type:${type}`,
  contentSlug: (slug: string) => `content-slug:${slug}`,
  contentList: (type: string, page: number) => `content-list:${type}:page-${page}`,

  // Category/taxonomy tags
  category: (category: string) => `category:${category}`,
  tag: (tag: string) => `tag:${tag}`,

  // Media tags
  media: (id: string) => `media:${id}`,
  mediaFolder: (folder: string) => `media-folder:${folder}`,

  // User tags
  user: (id: string) => `user:${id}`,

  // Search tags
  search: (query: string) => `search:${query}`,
} as const

export const CACHE_TTL = {
  // Short-lived (5 minutes)
  SHORT: 300,

  // Medium (30 minutes)
  MEDIUM: 1800,

  // Long (1 hour)
  LONG: 3600,

  // Very long (24 hours)
  VERY_LONG: 86400,

  // Week
  WEEK: 604800,

  // Never revalidate (only on-demand)
  NEVER: false as const,
} as const

/**
 * Cache presets for different content types
 */
export const CACHE_PRESETS = {
  // Dynamic content (news, feeds)
  dynamic: {
    revalidate: CACHE_TTL.SHORT,
    tags: [] as string[],
  },

  // Semi-dynamic (blog posts, articles)
  semiDynamic: {
    revalidate: CACHE_TTL.LONG,
    tags: [] as string[],
  },

  // Static (pages, documentation)
  static: {
    revalidate: CACHE_TTL.VERY_LONG,
    tags: [] as string[],
  },

  // On-demand only (no time-based revalidation)
  onDemand: {
    revalidate: CACHE_TTL.NEVER,
    tags: [] as string[],
  },
} as const

/**
 * Get cache config for content
 */
export function getContentCacheConfig(contentType: string, id?: string, slug?: string) {
  const tags: string[] = [
    CACHE_TAGS.ALL_CONTENT,
    CACHE_TAGS.contentType(contentType),
  ]

  if (id) {
    tags.push(CACHE_TAGS.content(id))
  }

  if (slug) {
    tags.push(CACHE_TAGS.contentSlug(slug))
  }

  return {
    tags,
    revalidate: CACHE_TTL.LONG,
  }
}

/**
 * Get cache config for content list
 */
export function getContentListCacheConfig(contentType: string, page: number = 1) {
  return {
    tags: [
      CACHE_TAGS.ALL_CONTENT,
      CACHE_TAGS.contentType(contentType),
      CACHE_TAGS.contentList(contentType, page),
    ],
    revalidate: CACHE_TTL.LONG,
  }
}

/**
 * Get cache config for search
 */
export function getSearchCacheConfig(query: string) {
  return {
    tags: [
      CACHE_TAGS.ALL_CONTENT,
      CACHE_TAGS.search(query),
    ],
    revalidate: CACHE_TTL.MEDIUM,
  }
}

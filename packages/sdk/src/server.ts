/**
 * MDHAPS SDK - Server-side utilities for Next.js
 * Use this in Server Components and API routes
 */

import type { Content, ContentListResponse, QueryOptions, SearchResponse } from './types';

interface ServerConfig {
  apiUrl: string;
  revalidate?: number | false;
  tags?: string[];
}

interface NextFetchRequestInit extends RequestInit {
  next?: {
    revalidate?: number | false;
    tags?: string[];
  };
}

/**
 * Error thrown for non-2xx API responses. Carries the HTTP status so callers
 * can tell a real "not found" apart from a server or network failure.
 */
export class APIResponseError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = 'APIResponseError';
    this.status = status;
  }
}

async function fetchAPI<T>(path: string, config: ServerConfig, options?: RequestInit): Promise<T> {
  const url = `${config.apiUrl}/${path}`;

  const fetchOptions: NextFetchRequestInit = {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options?.headers,
    },
  };

  // Next.js caching options
  if (config.revalidate !== undefined || config.tags) {
    fetchOptions.next = {
      revalidate: config.revalidate,
      tags: config.tags,
    };
  }

  const response = await fetch(url, fetchOptions);

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
    throw new APIResponseError(error.detail || `HTTP ${response.status}`, response.status);
  }

  return response.json();
}

/** Keep the same parent tags on both translated and original pages.
 * Next.js drops tags longer than 256 UTF-16 code units. A valid slug can
 * exceed that limit together with its prefix. Never truncate it to another
 * page's tag: the type and collection tags still invalidate these entries.
 */
export function contentCacheTags(contentType: string, slug?: string): string[] {
  const type = `content-${contentType}`;
  const tags = slug === undefined ? [type, 'content'] : [`${type}-${slug}`, type, 'content'];
  return tags.filter((tag) => tag.length <= 256);
}

/**
 * Get content list (server-side)
 */
export async function getContent<TFields extends object = Record<string, unknown>>(
  contentType: string,
  options?: QueryOptions & { config: ServerConfig }
): Promise<ContentListResponse<TFields>> {
  const { config, ...queryOptions } = options || { config: { apiUrl: '' } };

  const params = new URLSearchParams();
  if (queryOptions.page) params.set('page', String(queryOptions.page));
  if (queryOptions.limit) params.set('limit', String(queryOptions.limit));
  if (queryOptions.status) params.set('status', queryOptions.status);
  if (queryOptions.tag) params.set('tag', queryOptions.tag);
  if (queryOptions.locale) params.set('locale', queryOptions.locale);

  const query = params.toString();
  const path = `content/${encodeURIComponent(contentType)}${query ? `?${query}` : ''}`;

  return fetchAPI<ContentListResponse<TFields>>(path, {
    ...config,
    tags: contentCacheTags(contentType),
  });
}

/**
 * Get single content by slug (server-side).
 *
 * Returns null only when the API itself says the content does not exist
 * (a genuine 404). Server errors, network failures and timeouts are
 * rethrown: a temporary outage must surface as an error page with a retry,
 * not look like a missing post.
 */
export async function getContentBySlug<TFields extends object = Record<string, unknown>>(
  contentType: string,
  slug: string,
  config: ServerConfig,
  includeTranslation?: string
): Promise<Content<TFields> | null> {
  const query = includeTranslation
    ? `?include_translation=${encodeURIComponent(includeTranslation)}`
    : '';
  try {
    return await fetchAPI<Content<TFields>>(
      `content/${encodeURIComponent(contentType)}/${encodeURIComponent(slug)}${query}`,
      {
        ...config,
        tags: contentCacheTags(contentType, slug),
      }
    );
  } catch (error) {
    if (error instanceof APIResponseError && error.status === 404) {
      return null;
    }
    throw error;
  }
}

export async function getContentPreview<TFields extends object = Record<string, unknown>>(
  contentType: string,
  slug: string,
  draftToken: string,
  config: ServerConfig
): Promise<Content<TFields> | null> {
  const params = new URLSearchParams({ draft_token: draftToken, require_preview: 'true' });
  try {
    return await fetchAPI<Content<TFields>>(
      `content/${encodeURIComponent(contentType)}/${encodeURIComponent(slug)}?${params.toString()}`,
      { apiUrl: config.apiUrl },
      { cache: 'no-store' }
    );
  } catch (error) {
    if (error instanceof APIResponseError && error.status === 404) {
      return null;
    }
    throw error;
  }
}

/**
 * Full-text search over published content (server-side, not cached).
 * Returns null when search is not set up on the server (the API answers 503).
 */
export async function searchContent(
  query: string,
  options: {
    config: ServerConfig;
    contentType?: string;
    limit?: number;
    offset?: number;
    locale?: string;
    /** e.g. the visitor's User-Agent and X-Forwarded-For, for search analytics */
    headers?: Record<string, string>;
  }
): Promise<SearchResponse | null> {
  const params = new URLSearchParams({ q: query });
  if (options.contentType) params.set('content_type', options.contentType);
  if (options.limit) params.set('limit', String(options.limit));
  if (options.offset) params.set('offset', String(options.offset));
  if (options.locale) params.set('locale', options.locale);

  const response = await fetch(`${options.config.apiUrl}/search?${params}`, {
    cache: 'no-store',
    headers: options.headers,
  });
  if (response.status === 503) return null;
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
    throw new Error(error.detail || `HTTP ${response.status}`);
  }
  return response.json();
}

/**
 * Create MDHAPS config from environment
 */
export function createServerConfig(options?: Partial<ServerConfig>): ServerConfig {
  // MDHAPS_API_URL is the full API base (…/api). NEXT_PUBLIC_API_URL is the API
  // host, as the admin and theme use it, so the /api prefix is added here.
  const publicUrl = process.env.NEXT_PUBLIC_API_URL?.replace(/\/+$/, '');
  const apiUrl =
    process.env.MDHAPS_API_URL?.replace(/\/+$/, '') ||
    (publicUrl && (publicUrl.endsWith('/api') ? publicUrl : `${publicUrl}/api`)) ||
    'http://localhost:8020/api';

  return {
    apiUrl,
    revalidate: 60, // Default: revalidate every 60 seconds
    ...options,
  };
}

/**
 * Helper to get all content for static generation
 */
export async function getAllContentSlugs(
  contentType: string,
  config: ServerConfig
): Promise<string[]> {
  const slugs: string[] = [];
  const limit = 100;
  let page = 1;
  let pages = 1;

  do {
    const response = await getContent(contentType, {
      config,
      page,
      limit,
      status: 'published',
    });

    slugs.push(...response.items.map((item) => item.slug));
    pages = response.pages;
    page++;
  } while (page <= pages);

  return slugs;
}

/**
 * Generate static params for Next.js
 */
export async function generateContentParams(
  contentType: string,
  config?: ServerConfig
): Promise<Array<{ slug: string }>> {
  const serverConfig = config || createServerConfig();
  const slugs = await getAllContentSlugs(contentType, serverConfig);
  return slugs.map((slug) => ({ slug }));
}

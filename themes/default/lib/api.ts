import 'server-only';
import {
  CACHE_TAGS,
  getContentCacheConfig,
  getContentListCacheConfig,
  getSearchCacheConfig,
} from './cache-config';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8001';

export interface FetchOptions extends RequestInit {
  tags?: string[];
  revalidate?: number | false;
}

/**
 * Fetch wrapper with cache tags support
 *
 * @param endpoint - API endpoint (e.g., '/api/content/articles')
 * @param options - Fetch options with cache tags
 */
export async function fetchAPI<T = any>(endpoint: string, options: FetchOptions = {}): Promise<T> {
  const { tags = [], revalidate, ...fetchOptions } = options;

  const url = endpoint.startsWith('http') ? endpoint : `${API_URL}${endpoint}`;

  try {
    const response = await fetch(url, {
      ...fetchOptions,
      next: {
        tags,
        revalidate,
      },
    });

    if (!response.ok) {
      throw new Error(`API error: ${response.status} ${response.statusText}`);
    }

    return await response.json();
  } catch (error) {
    console.error(`Failed to fetch ${url}:`, error);
    throw error;
  }
}

/**
 * Get content list with cache tags
 */
export async function getContentList(contentType: string, page: number = 1, limit: number = 10) {
  const cacheConfig = getContentListCacheConfig(contentType, page);

  return fetchAPI(`/api/content/${contentType}?page=${page}&limit=${limit}`, {
    tags: cacheConfig.tags,
    revalidate: cacheConfig.revalidate,
  });
}

/**
 * Get single content by slug with cache tags
 */
export async function getContentBySlug(slug: string, contentType: string = 'article') {
  const cacheConfig = getContentCacheConfig(contentType, undefined, slug);

  return fetchAPI(`/api/content/${contentType}/${slug}`, {
    tags: cacheConfig.tags,
    revalidate: cacheConfig.revalidate,
  });
}

/**
 * Get content by ID with cache tags
 */
export async function getContentById(id: string, contentType: string = 'article') {
  const cacheConfig = getContentCacheConfig(contentType, id);

  return fetchAPI(`/api/content/${id}`, {
    tags: cacheConfig.tags,
    revalidate: cacheConfig.revalidate,
  });
}

/**
 * Search content with cache tags
 */
export async function searchContent(
  query: string,
  filters?: string,
  sort?: string,
  limit: number = 20,
  locale?: string
) {
  const params = new URLSearchParams({
    q: query,
    limit: String(limit),
  });

  if (filters) params.append('filters', filters);
  if (sort) params.append('sort', sort);
  if (locale) params.append('locale', locale);

  const cacheConfig = getSearchCacheConfig(query);

  return fetchAPI(`/api/search?${params}`, {
    tags: cacheConfig.tags,
    revalidate: cacheConfig.revalidate,
  });
}

/**
 * Get media by ID
 */
export async function getMediaById(id: string) {
  return fetchAPI(`/api/media/${id}`, {
    tags: [CACHE_TAGS.media(id), CACHE_TAGS.ALL_MEDIA],
    revalidate: 3600,
  });
}

/**
 * Trigger cache revalidation via API
 */
export async function triggerRevalidation(
  type: 'tag' | 'path' | 'tags',
  value: string | string[],
  secret?: string
) {
  const body = {
    type,
    value,
    secret: secret || process.env.REVALIDATE_SECRET,
  };

  const response = await fetch(`${API_URL}/api/revalidate`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    throw new Error(`Revalidation failed: ${response.statusText}`);
  }

  return response.json();
}

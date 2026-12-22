/**
 * Type definitions for MDHAPS CMS
 */

export interface Content {
  id: string
  title: string
  slug: string
  content_type_id: string
  status: 'draft' | 'published'
  excerpt?: string
  body?: string
  content?: string
  fields?: Record<string, any>
  featured_image?: string
  author?: string
  tags?: string[]
  categories?: string[]
  published_at?: string
  created_at: string
  updated_at: string
}

export interface Media {
  id: string
  filename: string
  original_filename: string
  mime_type: string
  size: number
  url: string
  thumbnail_url?: string
  alt_text?: string
  caption?: string
  folder?: string
  uploaded_by: string
  created_at: string
}

export interface SearchResult {
  hits: Content[]
  estimatedTotalHits: number
  processingTimeMs: number
  query: string
  limit: number
  offset: number
}

export interface PaginatedResponse<T> {
  data: T[]
  total: number
  page: number
  limit: number
  total_pages: number
}

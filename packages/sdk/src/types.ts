/**
 * MDHAPS SDK Types
 */

export type FieldType =
  | 'text'
  | 'textarea'
  | 'richtext'
  | 'number'
  | 'boolean'
  | 'date'
  | 'datetime'
  | 'image'
  | 'file'
  | 'select'
  | 'relation'
  | 'object'
  | 'array'
  | 'blocks';

export interface BlockDefinition {
  /** Stored in each block's `type` property. */
  name: string;
  label: string;
  children: FieldDefinition[];
}

/** The recursive schema returned by the content-types endpoints. */
export interface FieldDefinition {
  name: string;
  type: FieldType;
  label: string;
  required?: boolean;
  default?: unknown;
  options?: string[] | null;
  relation_type?: string | null;
  placeholder?: string | null;
  help_text?: string | null;
  source?: string | null;
  children?: FieldDefinition[] | null;
  item?:
    | { type?: 'object'; children: FieldDefinition[] }
    | {
        type: Exclude<FieldType, 'array' | 'object' | 'blocks'>;
        children?: null;
        options?: string[] | null;
        relation_type?: string | null;
      }
    | null;
  block_types?: BlockDefinition[] | null;
  maxItems?: number | null;
}

export interface ContentTypeResponse {
  id: string;
  name: string;
  label: string;
  description: string | null;
  icon: string | null;
  fields: FieldDefinition[];
  created_at: string;
  updated_at: string;
  source?: string | null;
}

/** Supply an interface from mdhaps-codegen to type nested fields and blocks. */
export interface Content<TFields extends object = Record<string, unknown>> {
  /** Active published translations on the public single-item endpoint. */
  published_locales?: string[];
  /** Only returned for a matching public post or page when explicitly requested. */
  published_translation?: {
    locale_code: string;
    status: 'published';
    fields: Record<string, unknown>;
    meta: Record<string, unknown> | null;
  } | null;
  id: string;
  content_type_id: string;
  slug: string;
  status: 'draft' | 'published';
  version: number;
  fields: TFields;
  meta?: {
    title?: string;
    description?: string;
    og_title?: string;
    og_description?: string;
    image?: string;
    [key: string]: unknown;
  } | null;
  published_at: string | null;
  publish_at: string | null;
  unpublish_at: string | null;
  created_at: string;
  updated_at: string;
  created_by: string;
  updated_by: string;
}

export interface ContentListResponse<TFields extends object = Record<string, unknown>> {
  items: Content<TFields>[];
  total: number;
  page: number;
  limit: number;
  pages: number;
}

export interface ContentCreateInput<TFields extends object = Record<string, unknown>> {
  /** createContent fills this from its first argument. */
  content_type_id?: string;
  slug: string;
  fields?: TFields;
  meta?: Record<string, unknown>;
  status?: 'draft' | 'published';
  publish_at?: string | null;
  unpublish_at?: string | null;
}

export interface ContentUpdateInput<TFields extends object = Record<string, unknown>> {
  /** Version initially read by the editor. Stale updates receive HTTP 409. */
  expected_version?: number;
  slug?: string;
  /** Top-level fields are replaced as a unit. Null clears an optional field. */
  fields?: {
    [K in keyof TFields]?: TFields[K] | (undefined extends TFields[K] ? null : never);
  };
  meta?: Record<string, unknown>;
  status?: 'draft' | 'published';
  publish_at?: string | null;
  unpublish_at?: string | null;
}

export interface User {
  id: string;
  email: string;
  username: string;
  first_name?: string | null;
  last_name?: string | null;
  role: string;
  is_active: boolean;
  created_at: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface LoginResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: {
    id: string;
    email: string;
    username: string;
    first_name?: string | null;
    last_name?: string | null;
    role: string;
  };
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface FocalPoint {
  x: number;
  y: number;
}

export interface ImageVariant {
  url: string;
  width: number;
  height: number;
  size: number;
  mime_type: string;
}

export interface ImageMetadata {
  width: number | null;
  height: number | null;
  focal_point: FocalPoint | null;
  variants: ImageVariant[];
}

export interface MediaUpdateInput {
  alt_text?: string;
  caption?: string;
  folder?: string;
  focal_point?: FocalPoint | null;
}

export interface Media extends Partial<ImageMetadata> {
  id: string;
  filename: string;
  mime_type: string;
  size: number;
  url: string;
  folder?: string | null;
  alt_text?: string | null;
  caption?: string | null;
  uploaded_by?: string;
  created_at: string;
  updated_at: string;
}

export interface MediaListResponse {
  items: Media[];
  total: number;
  page: number;
  limit: number;
  pages: number;
}

export interface SDKConfig {
  apiUrl: string;
  accessToken?: string;
  refreshToken?: string;
  onTokenRefresh?: (tokens: TokenPair) => void;
}

export interface QueryOptions {
  page?: number;
  limit?: number;
  status?: 'draft' | 'published';
  tag?: string;
  /** Published field translations, with the source as fallback. */
  locale?: string;
}

export interface SearchHit {
  id: string;
  content_type_id: string;
  slug: string;
  status: string;
  title?: string;
  excerpt?: string;
  published_at?: string | null;
  tags?: string[];
  /** Matches wrapped in <mark>…</mark>; the rest of the text is not HTML-escaped */
  _formatted?: Partial<Record<'title' | 'excerpt' | 'body', string>>;
}

export interface SearchResponse {
  hits: SearchHit[];
  query: string;
  total: number;
  limit: number;
  offset: number;
  processing_time_ms: number;
}

export interface APIError {
  detail: string;
  status: number;
}

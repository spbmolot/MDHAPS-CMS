/**
 * MDHAPS SDK
 *
 * API client for MDHAPS CMS themes and applications
 *
 * @example
 * ```ts
 * import { createClient } from '@mdhaps/sdk'
 *
 * const client = createClient({
 *   apiUrl: 'http://localhost:8020/api',
 * })
 *
 * // Get content
 * const posts = await client.getContent('post', { limit: 10 })
 *
 * // Get single content
 * const post = await client.getContentBySlug('post', 'my-first-post')
 * ```
 */

export { MDHAPSClient, createClient } from './client';

export type {
  BlockDefinition,
  Content,
  ContentCreateInput,
  ContentListResponse,
  ContentTypeResponse,
  ContentUpdateInput,
  FieldDefinition,
  FieldType,
  FocalPoint,
  ImageMetadata,
  ImageVariant,
  LoginRequest,
  LoginResponse,
  Media,
  MediaListResponse,
  MediaUpdateInput,
  QueryOptions,
  SDKConfig,
  SearchHit,
  SearchResponse,
  TokenPair,
  User,
  APIError,
} from './types';

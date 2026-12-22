/**
 * MDHAPS API Client
 */

import ky, { type KyInstance, type Options } from 'ky';

import type {
  Content,
  ContentCreateInput,
  ContentListResponse,
  ContentTypeResponse,
  ContentUpdateInput,
  ImageMetadata,
  LoginRequest,
  LoginResponse,
  Media,
  MediaListResponse,
  MediaUpdateInput,
  QueryOptions,
  SDKConfig,
  TokenPair,
  User,
} from './types';

export class MDHAPSClient {
  private client: KyInstance;
  private config: SDKConfig;
  private accessToken?: string;
  private refreshToken?: string;
  private refreshing?: Promise<TokenPair | null>;
  private session = 0;

  constructor(config: SDKConfig) {
    this.config = config;
    this.accessToken = config.accessToken;
    this.refreshToken = config.refreshToken;

    this.client = ky.create({
      prefixUrl: config.apiUrl,
      hooks: {
        beforeRequest: [
          (request, options) => {
            options.context.session = this.session;
            if (this.accessToken) {
              request.headers.set('Authorization', `Bearer ${this.accessToken}`);
            }
          },
        ],
        afterResponse: [
          async (request, options, response) => {
            const session = options.context.session;
            if (response.status !== 401 || session !== this.session || !this.refreshToken) {
              return response;
            }
            // A slower 401 can arrive after the winning request has already rotated the pair.
            const sent = request.headers.get('Authorization');
            if (sent === (this.accessToken ? `Bearer ${this.accessToken}` : null)) {
              if (!this.refreshing) {
                this.refreshing = this.refreshTokens(this.refreshToken, this.session).finally(
                  () => {
                    if (session === this.session) this.refreshing = undefined;
                  }
                );
              }
              if (!(await this.refreshing)) return response;
            }
            if (session !== this.session || !this.accessToken) return response;
            request.headers.set('Authorization', `Bearer ${this.accessToken}`);
            // Replay the cloned request once. Do not run the refresh hook recursively.
            return ky(request, { retry: 0, throwHttpErrors: false });
          },
        ],
      },
    });
  }

  private async refreshTokens(token: string, session: number): Promise<TokenPair | null> {
    try {
      const tokens = await ky
        .post(`${this.config.apiUrl}/auth/refresh`, {
          json: { refresh_token: token },
        })
        .json<TokenPair>();

      if (session !== this.session) return null;
      this.accessToken = tokens.access_token;
      this.refreshToken = tokens.refresh_token;

      if (this.config.onTokenRefresh) {
        this.config.onTokenRefresh(tokens);
      }

      return tokens;
    } catch {
      if (session === this.session) this.clearTokens();
      return null;
    }
  }

  setTokens(accessToken: string, refreshToken?: string): void {
    this.session += 1;
    this.refreshing = undefined;
    this.accessToken = accessToken;
    this.refreshToken = refreshToken;
  }

  clearTokens(): void {
    this.session += 1;
    this.refreshing = undefined;
    this.accessToken = undefined;
    this.refreshToken = undefined;
  }

  // ============ Auth ============

  async login(credentials: LoginRequest): Promise<LoginResponse> {
    const response = await this.client
      .post('auth/login', { json: credentials })
      .json<LoginResponse>();
    this.setTokens(response.access_token, response.refresh_token);
    return response;
  }

  async logout(): Promise<void> {
    await this.client.post('auth/logout');
    this.clearTokens();
  }

  async getMe(): Promise<User> {
    return this.client.get('auth/me').json<User>();
  }

  // ============ Content ============

  async getContentTypes(): Promise<ContentTypeResponse[]> {
    return this.client.get('content-types').json<ContentTypeResponse[]>();
  }

  async getContentType(name: string): Promise<ContentTypeResponse> {
    return this.client.get(`content-types/${encodeURIComponent(name)}`).json<ContentTypeResponse>();
  }

  async getContent<TFields extends object = Record<string, unknown>>(
    contentType: string,
    options?: QueryOptions
  ): Promise<ContentListResponse<TFields>> {
    const searchParams: Record<string, string | number> = {};

    if (options?.page) searchParams.page = options.page;
    if (options?.limit) searchParams.limit = options.limit;
    if (options?.status) searchParams.status = options.status;
    if (options?.tag) searchParams.tag = options.tag;
    if (options?.locale) searchParams.locale = options.locale;

    return this.client
      .get(`content/${contentType}`, { searchParams })
      .json<ContentListResponse<TFields>>();
  }

  async getContentBySlug<TFields extends object = Record<string, unknown>>(
    contentType: string,
    slug: string
  ): Promise<Content<TFields>> {
    return this.client.get(`content/${contentType}/${slug}`).json<Content<TFields>>();
  }

  // Untyped writes still return all fields. Inferring the result from a
  // partial update would hide the unchanged fields from existing callers.
  async createContent(contentType: string, data: ContentCreateInput): Promise<Content>;
  async createContent<TFields extends object>(
    contentType: string,
    data: ContentCreateInput<TFields>
  ): Promise<Content<TFields>>;
  async createContent<TFields extends object>(
    contentType: string,
    data: ContentCreateInput<TFields>
  ): Promise<Content<TFields>> {
    return this.client
      .post(`content/${contentType}`, { json: { ...data, content_type_id: contentType } })
      .json<Content<TFields>>();
  }

  async updateContent(
    contentType: string,
    slug: string,
    data: ContentUpdateInput
  ): Promise<Content>;
  async updateContent<TFields extends object>(
    contentType: string,
    slug: string,
    data: ContentUpdateInput<TFields>
  ): Promise<Content<TFields>>;
  async updateContent<TFields extends object>(
    contentType: string,
    slug: string,
    data: ContentUpdateInput<TFields>
  ): Promise<Content<TFields>> {
    return this.client
      .put(`content/${contentType}/${slug}`, { json: data })
      .json<Content<TFields>>();
  }

  async deleteContent(contentType: string, slug: string, expectedVersion?: number): Promise<void> {
    await this.client.delete(`content/${contentType}/${slug}`, {
      searchParams: expectedVersion === undefined ? {} : { expected_version: expectedVersion },
    });
  }

  async publishContent<TFields extends object = Record<string, unknown>>(
    contentType: string,
    slug: string,
    expectedVersion?: number
  ): Promise<Content<TFields>> {
    return this.client
      .post(`content/${contentType}/${slug}/publish`, {
        searchParams: expectedVersion === undefined ? {} : { expected_version: expectedVersion },
      })
      .json<Content<TFields>>();
  }

  async unpublishContent<TFields extends object = Record<string, unknown>>(
    contentType: string,
    slug: string,
    expectedVersion?: number
  ): Promise<Content<TFields>> {
    return this.client
      .post(`content/${contentType}/${slug}/unpublish`, {
        searchParams: expectedVersion === undefined ? {} : { expected_version: expectedVersion },
      })
      .json<Content<TFields>>();
  }

  // ============ Media ============

  async getMedia(options?: QueryOptions): Promise<MediaListResponse> {
    const searchParams: Record<string, string | number> = {};

    if (options?.page) searchParams.page = options.page;
    if (options?.limit) searchParams.limit = options.limit;

    return this.client.get('media', { searchParams }).json<MediaListResponse>();
  }

  async getMediaById(id: string): Promise<Media> {
    return this.client.get(`media/${id}`).json<Media>();
  }

  /** Public layout metadata for up to 50 local /uploads/ paths per request. */
  async getMediaVariants(urls: string[]): Promise<Record<string, ImageMetadata>> {
    if (!urls.length) return {};
    const searchParams = new URLSearchParams();
    for (const url of new Set(urls)) searchParams.append('url', url);
    return this.client
      .get('media/variants', { searchParams })
      .json<Record<string, ImageMetadata>>();
  }

  async updateMedia(id: string, data: MediaUpdateInput): Promise<Media> {
    return this.client.put(`media/${encodeURIComponent(id)}`, { json: data }).json<Media>();
  }

  async uploadMedia(file: File, folder?: string): Promise<Media> {
    const formData = new FormData();
    formData.append('file', file);
    if (folder) formData.append('folder', folder);

    return this.client.post('media/upload', { body: formData }).json<Media>();
  }

  async deleteMedia(id: string): Promise<void> {
    await this.client.delete(`media/${id}`);
  }

  // ============ Raw request ============

  async request<T>(path: string, options?: Options): Promise<T> {
    return this.client(path, options).json<T>();
  }
}

export function createClient(config: SDKConfig): MDHAPSClient {
  return new MDHAPSClient(config);
}

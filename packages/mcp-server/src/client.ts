import { TextDecoder } from 'node:util';

import { ApiError, type ApiScope, redactSecret } from './errors.js';

export type FetchLike = (input: string | URL | Request, init?: RequestInit) => Promise<Response>;

export interface ApiClientOptions {
  apiUrl: string;
  apiKey: string;
  timeoutMs?: number;
  maxResponseBytes?: number;
  fetchImpl?: FetchLike;
}

interface RequestOptions {
  query?: Record<string, string | number | boolean | null | undefined>;
  requiredScope: ApiScope;
}

type QueryValue = string | number | boolean | null | undefined;

const DEFAULT_TIMEOUT_MS = 10_000;
const DEFAULT_MAX_RESPONSE_BYTES = 5 * 1024 * 1024;
const MAX_ERROR_DETAIL_LENGTH = 1_000;

class ResponseBodyTooLargeError extends Error {
  constructor() {
    super('Response body exceeded the configured maximum size');
    this.name = 'ResponseBodyTooLargeError';
  }
}

function truncate(value: string): string {
  return value.length > MAX_ERROR_DETAIL_LENGTH
    ? `${value.slice(0, MAX_ERROR_DETAIL_LENGTH)}…`
    : value;
}

async function readResponseTextWithLimit(response: Response, maxBytes: number): Promise<string> {
  if (response.body === null) return '';

  const reader = response.body.getReader();
  const chunks: Uint8Array[] = [];
  let totalBytes = 0;

  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      if (!value) continue;

      totalBytes += value.byteLength;
      if (totalBytes > maxBytes) {
        throw new ResponseBodyTooLargeError();
      }
      chunks.push(value);
    }
  } catch (error) {
    await reader.cancel().catch(() => undefined);
    throw error;
  }

  const bytes = new Uint8Array(totalBytes);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return new TextDecoder().decode(bytes);
}

/**
 * Small read-only HTTP client for the public MDHAPS REST API.
 * It intentionally uses only HTTP; the MCP server never opens the CMS database.
 */
export class MDHAPSApiClient {
  private readonly apiUrl: string;
  private readonly apiKey: string;
  private readonly timeoutMs: number;
  private readonly maxResponseBytes: number;
  private readonly fetchImpl: FetchLike;

  constructor(options: ApiClientOptions) {
    this.apiUrl = options.apiUrl.replace(/\/+$/, '');
    this.apiKey = options.apiKey;
    this.timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS;
    this.maxResponseBytes = options.maxResponseBytes ?? DEFAULT_MAX_RESPONSE_BYTES;
    this.fetchImpl = options.fetchImpl ?? fetch;
  }

  private url(path: string, query?: Record<string, QueryValue>): URL {
    const url = new URL(`${this.apiUrl}/${path}`);
    for (const [key, value] of Object.entries(query ?? {})) {
      if (value !== undefined && value !== null) {
        url.searchParams.set(key, String(value));
      }
    }
    return url;
  }

  private redact(value: string): string {
    return redactSecret(value, this.apiKey);
  }

  private redactJson(value: unknown): unknown {
    if (typeof value === 'string') return this.redact(value);
    if (Array.isArray(value)) return value.map((item) => this.redactJson(item));
    if (value !== null && typeof value === 'object') {
      return Object.fromEntries(
        Object.entries(value as Record<string, unknown>).map(([key, item]) => [
          this.redact(key),
          this.redactJson(item),
        ])
      );
    }
    return value;
  }

  private responseDetail(bodyText: string): string {
    if (!bodyText) return '';
    try {
      const parsed: unknown = JSON.parse(bodyText);
      if (typeof parsed === 'string') return this.redact(parsed);
      if (parsed && typeof parsed === 'object' && 'detail' in parsed) {
        const detail = (parsed as { detail: unknown }).detail;
        return this.redact(typeof detail === 'string' ? detail : JSON.stringify(detail));
      }
      return this.redact(JSON.stringify(parsed));
    } catch {
      return this.redact(bodyText);
    }
  }

  private async get<T = unknown>(path: string, options: RequestOptions): Promise<T> {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), this.timeoutMs);
    const headers: Record<string, string> = {
      Accept: 'application/json',
      'X-API-Key': this.apiKey,
    };

    let response!: Response;
    let responseStatus = 0;
    let bodyText = '';
    let readingBody = false;
    try {
      response = await this.fetchImpl(this.url(path, options.query), {
        method: 'GET',
        headers,
        redirect: 'error',
        signal: controller.signal,
      });
      responseStatus = response.status;
      readingBody = true;
      bodyText = await readResponseTextWithLimit(response, this.maxResponseBytes);
    } catch (error) {
      if (controller.signal.aborted) {
        throw new ApiError(
          `MDHAPS API request timed out after ${this.timeoutMs} ms`,
          0,
          options.requiredScope
        );
      }
      if (error instanceof ResponseBodyTooLargeError) {
        throw new ApiError(
          `MDHAPS API response exceeded the configured maximum size of ${this.maxResponseBytes} bytes (MDHAPS_API_MAX_RESPONSE_BYTES). Reduce the requested result size or increase the limit only if this size is expected.`,
          responseStatus,
          options.requiredScope
        );
      }
      const reason = error instanceof Error ? error.message : String(error);
      const action = readingBody ? 'read the complete response from' : 'connect to';
      throw new ApiError(
        `Could not ${action} the MDHAPS API: ${this.redact(reason)}`,
        0,
        options.requiredScope
      );
    } finally {
      clearTimeout(timeout);
    }

    if (!response.ok) {
      const detail = truncate(this.responseDetail(bodyText));
      if (response.status === 401) {
        throw new ApiError(
          `Authentication failed (401). The API key is missing, invalid, expired, or revoked. Check MDHAPS_API_KEY without exposing its value.${detail ? ` API detail: ${detail}` : ''}`,
          response.status,
          options.requiredScope
        );
      }
      if (response.status === 403) {
        throw new ApiError(
          `Permission denied (403). The API key does not allow this read operation; required scope: ${options.requiredScope} (or a scope that implies it, such as *).${detail ? ` API detail: ${detail}` : ''}`,
          response.status,
          options.requiredScope
        );
      }
      throw new ApiError(
        `MDHAPS API request failed with HTTP ${response.status}.${detail ? ` ${detail}` : ''}`,
        response.status,
        options.requiredScope
      );
    }

    if (response.status === 204 || !bodyText) {
      return undefined as T;
    }
    try {
      return this.redactJson(JSON.parse(bodyText)) as T;
    } catch {
      throw new ApiError(
        'MDHAPS API returned invalid JSON',
        response.status,
        options.requiredScope
      );
    }
  }

  listContentTypes(): Promise<unknown> {
    return this.get('content-types', { requiredScope: 'read:content' });
  }

  listContent(input: {
    type: string;
    status?: 'draft' | 'published';
    page?: number;
    limit?: number;
  }): Promise<unknown> {
    return this.get(`content/${encodeURIComponent(input.type)}`, {
      query: { page: input.page, limit: input.limit, status: input.status },
      requiredScope: 'read:content',
    });
  }

  getContent(type: string, slug: string): Promise<unknown> {
    return this.get(`content/${encodeURIComponent(type)}/${encodeURIComponent(slug)}`, {
      requiredScope: 'read:content',
    });
  }

  searchContent(input: {
    query: string;
    locale?: string;
    type?: string;
    limit?: number;
    offset?: number;
  }): Promise<unknown> {
    return this.get('search', {
      query: {
        q: input.query,
        locale: input.locale,
        content_type: input.type,
        limit: input.limit,
        offset: input.offset,
      },
      requiredScope: 'read:search',
    });
  }
}

import { randomBytes } from 'node:crypto';
import { createServer } from 'node:http';
import { ReadableStream } from 'node:stream/web';
import { gzipSync } from 'node:zlib';

import { describe, expect, it } from 'vitest';

import { MDHAPSApiClient, type FetchLike } from '../src/client.js';
import { ApiError } from '../src/errors.js';

const API_KEY = randomBytes(32).toString('hex');
const API_URL = 'http://localhost:8020/api';

interface CapturedRequest {
  url: string;
  method: string;
  headers: Record<string, string>;
  body?: string;
  redirect?: string;
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json' },
  });
}

function streamingResponse(chunks: string[], status = 200): Response {
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) {
        controller.enqueue(Buffer.from(chunk, 'utf8'));
      }
      controller.close();
    },
  });
  return new Response(stream, {
    status,
    headers: { 'content-type': 'application/json' },
  });
}

function createClient(
  responder: (call: CapturedRequest) => Response | Promise<Response>,
  options: { timeoutMs?: number; maxResponseBytes?: number } = {}
) {
  const calls: CapturedRequest[] = [];
  const fetchImpl: FetchLike = async (input, init) => {
    const captured: CapturedRequest = {
      url: String(input),
      method: init?.method ?? 'GET',
      headers: (init?.headers ?? {}) as Record<string, string>,
      body: typeof init?.body === 'string' ? init.body : undefined,
      redirect: init?.redirect,
    };
    calls.push(captured);
    return responder(captured);
  };
  const client = new MDHAPSApiClient({
    apiUrl: API_URL,
    apiKey: API_KEY,
    timeoutMs: options.timeoutMs,
    maxResponseBytes: options.maxResponseBytes,
    fetchImpl,
  });
  return { client, calls };
}

describe('MDHAPSApiClient', () => {
  it('sends X-API-Key and maps list pagination/query parameters', async () => {
    const { client, calls } = createClient(() => jsonResponse({ items: [] }));

    await client.listContent({ type: 'post type', status: 'draft', page: 2, limit: 50 });

    expect(calls).toHaveLength(1);
    expect(calls[0].url).toBe(
      'http://localhost:8020/api/content/post%20type?page=2&limit=50&status=draft'
    );
    expect(calls[0].method).toBe('GET');
    expect(calls[0].headers['X-API-Key']).toBe(API_KEY);
    expect(calls[0].headers.Authorization).toBeUndefined();
    expect(calls[0].headers.Accept).toBe('application/json');
    expect(calls[0].body).toBeUndefined();
    expect(calls[0].redirect).toBe('error');
  });

  it('maps content type and get_content paths with escaped path segments', async () => {
    const { client, calls } = createClient(() => jsonResponse({ id: '1' }));

    await client.listContentTypes();
    await client.getContent('post/type', 'old/slug');

    expect(calls[0].method).toBe('GET');
    expect(calls[0].url).toBe('http://localhost:8020/api/content-types');
    expect(calls[1].method).toBe('GET');
    expect(calls[1].url).toBe('http://localhost:8020/api/content/post%2Ftype/old%2Fslug');
  });

  it('maps only supported search parameters to the backend names', async () => {
    const { client, calls } = createClient(() => jsonResponse({ hits: [] }));

    await client.searchContent({
      query: 'hello world',
      locale: 'en',
      type: 'post',
      limit: 5,
      offset: 10,
    });

    const url = new URL(calls[0].url);
    expect(url.pathname).toBe('/api/search');
    expect(url.searchParams.get('q')).toBe('hello world');
    expect(url.searchParams.get('locale')).toBe('en');
    expect(url.searchParams.get('content_type')).toBe('post');
    expect(url.searchParams.get('limit')).toBe('5');
    expect(url.searchParams.get('offset')).toBe('10');
    expect(url.searchParams.get('status')).toBeNull();
    expect(calls[0].method).toBe('GET');
  });

  it('does not expose write or media methods on the read-only client surface', () => {
    const { client } = createClient(() => jsonResponse({}));
    const surface = client as unknown as Record<string, unknown>;

    for (const name of [
      'createContent',
      'updateContent',
      'publishContent',
      'unpublishContent',
      'deleteContent',
      'listMedia',
      'getMedia',
    ]) {
      expect(surface[name]).toBeUndefined();
    }
  });

  it('accepts a streamed response just below the configured byte limit without content-length', async () => {
    const body = JSON.stringify({ items: ['abcdefghij'] });
    const maxResponseBytes = Buffer.byteLength(body, 'utf8') + 1;
    const { client } = createClient(
      () => {
        const response = streamingResponse([body]);
        expect(response.headers.get('content-length')).toBeNull();
        return response;
      },
      { maxResponseBytes }
    );

    await expect(client.listContentTypes()).resolves.toEqual({ items: ['abcdefghij'] });
  });

  it('rejects a response over the byte limit without content-length and without leaking the key', async () => {
    const maxResponseBytes = 24;
    const { client } = createClient(
      () => {
        const response = streamingResponse([
          '{"detail":"',
          API_KEY,
          '","padding":"abcdefghijklmnopqrstuvwxyz"}',
        ]);
        expect(response.headers.get('content-length')).toBeNull();
        return response;
      },
      { maxResponseBytes }
    );

    let error: unknown;
    try {
      await client.listContentTypes();
    } catch (caught) {
      error = caught;
    }

    expect(error).toBeInstanceOf(ApiError);
    const message = (error as Error).message;
    expect(message).toContain(`maximum size of ${maxResponseBytes} bytes`);
    expect(message).toContain('MDHAPS_API_MAX_RESPONSE_BYTES');
    expect(message).not.toContain(API_KEY);
  });

  it('counts decompressed bytes when a compressed response exceeds the limit', async () => {
    const body = JSON.stringify({ padding: 'a'.repeat(1_000) });
    const compressed = gzipSync(Buffer.from(body, 'utf8'));
    const maxResponseBytes = 128;
    expect(compressed.length).toBeLessThan(maxResponseBytes);
    expect(Buffer.byteLength(body, 'utf8')).toBeGreaterThan(maxResponseBytes);

    const server = createServer((_request, response) => {
      response.writeHead(200, {
        'content-type': 'application/json',
        'content-encoding': 'gzip',
        'content-length': compressed.length,
        connection: 'close',
      });
      response.end(compressed);
    });
    await new Promise<void>((resolve, reject) => {
      server.once('error', reject);
      server.listen(0, '127.0.0.1', () => resolve());
    });

    try {
      const address = server.address();
      if (!address || typeof address === 'string') {
        throw new Error('Test server did not expose a TCP port');
      }
      const client = new MDHAPSApiClient({
        apiUrl: `http://127.0.0.1:${address.port}/api`,
        apiKey: API_KEY,
        maxResponseBytes,
      });

      await expect(client.listContentTypes()).rejects.toThrow(
        `maximum size of ${maxResponseBytes} bytes`
      );
    } finally {
      await new Promise<void>((resolve, reject) => {
        server.close((error) => (error ? reject(error) : resolve()));
      });
    }
  });

  it('preserves dangerous JSON keys as own properties without prototype pollution', async () => {
    const body =
      '{"__proto__":{"polluted":true},"constructor":{"own":true},"prototype":{"own":true},"nested":{"__proto__":{"inner":true}}}';
    const { client } = createClient(() => streamingResponse([body]));

    const result = (await client.getContent('post', 'hello')) as Record<string, unknown>;

    expect(Object.prototype.hasOwnProperty.call(result, '__proto__')).toBe(true);
    expect(Object.prototype.hasOwnProperty.call(result, 'constructor')).toBe(true);
    expect(Object.prototype.hasOwnProperty.call(result, 'prototype')).toBe(true);
    expect(JSON.stringify(result)).toBe(body);
    expect((Object.prototype as Record<string, unknown>).polluted).toBeUndefined();
  });

  it('redacts the API key if API response data echoes it', async () => {
    const { client } = createClient(() =>
      jsonResponse({ nested: { token: API_KEY }, [API_KEY]: 'value' })
    );

    const result = await client.getContent('post', 'hello');
    const serialized = JSON.stringify(result);

    expect(serialized).toContain('[redacted-api-key]');
    expect(serialized).not.toContain(API_KEY);
  });

  it('explains 401 without leaking the key even if the response echoes it', async () => {
    const { client } = createClient(() => jsonResponse({ detail: `invalid key ${API_KEY}` }, 401));

    let error: unknown;
    try {
      await client.listContentTypes();
    } catch (caught) {
      error = caught;
    }

    expect(error).toBeInstanceOf(ApiError);
    const message = (error as Error).message;
    expect(message).toContain('Authentication failed (401)');
    expect(message).toContain('[redacted-api-key]');
    expect(message).not.toContain(API_KEY);
  });

  it('explains the missing read scope on 403 without leaking the key', async () => {
    const { client } = createClient(() =>
      jsonResponse({ detail: `Insufficient permissions for ${API_KEY}` }, 403)
    );

    let error: unknown;
    try {
      await client.searchContent({ query: 'hello' });
    } catch (caught) {
      error = caught;
    }

    const message = (error as Error).message;
    expect(message).toContain('Permission denied (403)');
    expect(message).toContain('read:search');
    expect(message).toContain('[redacted-api-key]');
    expect(message).not.toContain(API_KEY);
  });

  it('returns a timeout error without implementation details or secrets', async () => {
    const fetchImpl: FetchLike = (_input, init) =>
      new Promise<Response>((_resolve, reject) => {
        init?.signal?.addEventListener('abort', () => reject(new Error('socket aborted')));
      });
    const client = new MDHAPSApiClient({
      apiUrl: API_URL,
      apiKey: API_KEY,
      timeoutMs: 5,
      fetchImpl,
    });

    await expect(client.getContent('post', 'hello')).rejects.toThrow(/timed out after 5 ms/);
  });
});

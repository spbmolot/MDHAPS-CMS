import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { InMemoryTransport } from '@modelcontextprotocol/sdk/inMemory.js';
import { afterEach, describe, expect, it } from 'vitest';

import { MDHAPSApiClient, type FetchLike } from '../src/client.js';
import { createMcpServer } from '../src/server.js';

const API_KEY = 'mk_live_server_test_secret_123456789';

interface CapturedRequest {
  url: string;
  method: string;
  headers: Record<string, string>;
  body?: string;
}

interface ConnectedHarness {
  client: Client;
  calls: CapturedRequest[];
  close: () => Promise<void>;
}

const activeClosers: Array<() => Promise<void>> = [];

afterEach(async () => {
  while (activeClosers.length > 0) {
    const close = activeClosers.pop();
    if (close) await close();
  }
});

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json' },
  });
}

function textContent(result: unknown): string {
  if (!result || typeof result !== 'object' || !('content' in result)) return '';
  const content = (result as { content?: Array<{ type: string; text?: string }> }).content;
  return content?.map((item) => (item.type === 'text' ? (item.text ?? '') : '')).join('\n') ?? '';
}

async function connectHarness(
  responder: (call: CapturedRequest) => Response | Promise<Response>
): Promise<ConnectedHarness> {
  const calls: CapturedRequest[] = [];
  const fetchImpl: FetchLike = async (input, init) => {
    const captured: CapturedRequest = {
      url: String(input),
      method: init?.method ?? 'GET',
      headers: (init?.headers ?? {}) as Record<string, string>,
      body: typeof init?.body === 'string' ? init.body : undefined,
    };
    calls.push(captured);
    return responder(captured);
  };
  const apiClient = new MDHAPSApiClient({
    apiUrl: 'http://localhost:8020/api',
    apiKey: API_KEY,
    fetchImpl,
  });
  const server = createMcpServer(apiClient);
  const client = new Client({ name: 'mdhaps-mcp-test-client', version: '0.0.1' });
  const [clientTransport, serverTransport] = InMemoryTransport.createLinkedPair();
  await Promise.all([client.connect(clientTransport), server.connect(serverTransport)]);

  const close = async () => {
    await Promise.allSettled([client.close(), server.close()]);
  };
  activeClosers.push(close);
  return { client, calls, close };
}

describe('MCP server smoke tests', () => {
  it('initializes through the MCP SDK and registers exactly the read-only tools', async () => {
    const { client } = await connectHarness(() => jsonResponse({}));

    expect(client.getServerVersion()).toMatchObject({ name: 'mdhaps-mcp-server' });
    const result = await client.listTools();
    const names = result.tools.map((tool) => tool.name);

    expect(names).toEqual(['list_content_types', 'list_content', 'get_content', 'search']);
    expect(names).not.toContain('create_content');
    expect(names).not.toContain('update_content');
    expect(names).not.toContain('publish_content');
    expect(names).not.toContain('unpublish_content');
    expect(names).not.toContain('delete_content');
    expect(names).not.toContain('list_media');
    expect(names).not.toContain('get_media');
    for (const tool of result.tools) {
      expect(tool.annotations?.readOnlyHint).toBe(true);
      expect(tool.annotations?.destructiveHint).not.toBe(true);
      if (tool.name !== 'list_content_types') {
        expect(tool.inputSchema.additionalProperties).toBe(false);
      }
    }
  });

  it('calls list_content_types through the MCP protocol', async () => {
    const { client, calls } = await connectHarness(() => jsonResponse([{ name: 'post' }]));

    const result = await client.callTool({ name: 'list_content_types', arguments: {} });

    expect(result.isError).not.toBe(true);
    expect(result.structuredContent).toEqual({ result: [{ name: 'post' }] });
    expect(calls).toHaveLength(1);
    expect(calls[0].method).toBe('GET');
    expect(calls[0].url).toBe('http://localhost:8020/api/content-types');
    expect(calls[0].headers['X-API-Key']).toBe(API_KEY);
  });

  it('calls list_content_types when the MCP client omits optional arguments', async () => {
    const { client, calls } = await connectHarness(() => jsonResponse([{ name: 'post' }]));

    const result = await client.callTool({ name: 'list_content_types' });

    expect(result.isError).not.toBe(true);
    expect(result.structuredContent).toEqual({ result: [{ name: 'post' }] });
    expect(calls).toHaveLength(1);
    expect(calls[0].method).toBe('GET');
    expect(calls[0].url).toBe('http://localhost:8020/api/content-types');
  });

  it('preserves nested definitions and ordered blocks through read-only tools', async () => {
    const children = [{ name: 'title', label: 'Title', type: 'text', required: true }];
    const field = {
      name: 'sections',
      type: 'blocks',
      block_types: [{ name: 'hero', label: 'Hero', children }],
      maxItems: 10,
    };
    const types = [{ name: 'page', fields: [field] }];
    const page = {
      slug: 'home',
      fields: {
        sections: [
          { type: 'hero', title: 'First' },
          { type: 'hero', title: 'Second' },
        ],
      },
    };
    const { client } = await connectHarness(({ url }) =>
      jsonResponse(url.endsWith('/content-types') ? types : page)
    );
    const schema = await client.callTool({ name: 'list_content_types' });
    const content = await client.callTool({
      name: 'get_content',
      arguments: { type: 'page', slug: 'home' },
    });
    expect(schema.structuredContent).toEqual({ result: types });
    expect(content.structuredContent).toEqual(page);
    expect(JSON.parse(textContent(content))).toEqual(page);
  });

  it('rejects unknown input properties for the zero-argument tool', async () => {
    const { client, calls } = await connectHarness(() => jsonResponse({}));

    const result = await client.callTool({
      name: 'list_content_types',
      arguments: { unexpected: true },
    });

    expect(result.isError).toBe(true);
    expect(textContent(result)).toContain('Input validation error');
    expect(textContent(result)).toContain('unexpected');
    expect(calls).toHaveLength(0);
  });

  it('calls list_content through the MCP protocol and maps the HTTP request', async () => {
    const { client, calls } = await connectHarness(() =>
      jsonResponse({ items: [], total: 0, page: 2, limit: 5, pages: 0 })
    );

    const result = await client.callTool({
      name: 'list_content',
      arguments: { type: 'post', status: 'draft', page: 2, limit: 5 },
    });

    expect(result.isError).not.toBe(true);
    expect(textContent(result)).toContain('"total": 0');
    expect(calls).toHaveLength(1);
    expect(calls[0].method).toBe('GET');
    expect(calls[0].url).toBe('http://localhost:8020/api/content/post?page=2&limit=5&status=draft');
  });

  it('calls get_content and returns structured content', async () => {
    const { client, calls } = await connectHarness(() =>
      jsonResponse({ id: 'content-1', slug: 'hello' })
    );

    const result = await client.callTool({
      name: 'get_content',
      arguments: { type: 'post', slug: 'hello' },
    });

    expect(result.isError).not.toBe(true);
    expect(result.structuredContent).toMatchObject({ id: 'content-1', slug: 'hello' });
    expect(calls[0].method).toBe('GET');
    expect(calls[0].url).toBe('http://localhost:8020/api/content/post/hello');
  });

  it('calls search and maps only the contract-supported filters', async () => {
    const { client, calls } = await connectHarness(() => jsonResponse({ hits: [], total: 0 }));

    const result = await client.callTool({
      name: 'search',
      arguments: { query: 'hello', locale: 'en', type: 'post', limit: 5, offset: 10 },
    });

    expect(result.isError).not.toBe(true);
    expect(calls).toHaveLength(1);
    const url = new URL(calls[0].url);
    expect(url.pathname).toBe('/api/search');
    expect(url.searchParams.get('q')).toBe('hello');
    expect(url.searchParams.get('locale')).toBe('en');
    expect(url.searchParams.get('content_type')).toBe('post');
    expect(url.searchParams.get('limit')).toBe('5');
    expect(url.searchParams.get('offset')).toBe('10');
    expect(url.searchParams.get('status')).toBeNull();
  });

  it('maps 403 to a read-scope explanation without exposing the API key', async () => {
    const { client } = await connectHarness(() =>
      jsonResponse({ detail: `Insufficient permissions for ${API_KEY}` }, 403)
    );

    const result = await client.callTool({
      name: 'search',
      arguments: { query: 'hello' },
    });

    const text = textContent(result);
    expect(result.isError).toBe(true);
    expect(text).toContain('read:search');
    expect(text).toContain('[redacted-api-key]');
    expect(text).not.toContain(API_KEY);
  });

  it('redacts the API key from successful tool responses', async () => {
    const { client } = await connectHarness(() =>
      jsonResponse({ id: 'content-1', secretEcho: API_KEY })
    );

    const result = await client.callTool({
      name: 'get_content',
      arguments: { type: 'post', slug: 'hello' },
    });

    expect(result.isError).not.toBe(true);
    expect(textContent(result)).toContain('[redacted-api-key]');
    expect(textContent(result)).not.toContain(API_KEY);
    expect(JSON.stringify(result.structuredContent)).not.toContain(API_KEY);
  });

  it('rejects unknown input properties at the schema boundary', async () => {
    const { client, calls } = await connectHarness(() => jsonResponse({}));

    const result = await client.callTool({
      name: 'get_content',
      arguments: { type: 'post', slug: 'hello', unexpected: true },
    });

    expect(result.isError).toBe(true);
    expect(textContent(result)).toContain('Input validation error');
    expect(textContent(result)).toContain('unexpected');
    expect(calls).toHaveLength(0);
  });

  it('does not register a write tool even when one is called by name', async () => {
    const { client, calls } = await connectHarness(() => jsonResponse({}));

    const result = await client.callTool({
      name: 'delete_content',
      arguments: { type: 'post', slug: 'hello' },
    });

    expect(result.isError).toBe(true);
    expect(textContent(result)).toContain('not found');
    expect(calls).toHaveLength(0);
  });
});

import { describe, it, expect, vi } from 'vitest';

import { run } from '../src/cli.js';
import { fetchContentTypes, CodegenError } from '../src/fetch-types.js';

const SECRET_KEY = 'super-secret-key-12345';

function mockFetch(status: number, body: unknown): typeof fetch {
  return vi.fn(async () => {
    return new Response(typeof body === 'string' ? body : JSON.stringify(body), {
      status,
      statusText: status === 401 ? 'Unauthorized' : 'OK',
      headers: { 'content-type': 'application/json' },
    });
  }) as unknown as typeof fetch;
}

function harness() {
  const outLines: string[] = [];
  const errLines: string[] = [];
  const written: { path: string; content: string }[] = [];
  return {
    deps: {
      stdout: (l: string) => outLines.push(l),
      stderr: (l: string) => errLines.push(l),
      writeFileImpl: (async (path: unknown, content: unknown) => {
        written.push({ path: String(path), content: String(content) });
      }) as never,
      env: {} as NodeJS.ProcessEnv,
    },
    outLines,
    errLines,
    written,
  };
}

describe('run', () => {
  it('writes the generated file on success', async () => {
    const h = harness();
    const fetchImpl = mockFetch(200, [{ id: '1', name: 'post', label: 'Post', fields: [] }]);
    const code = await run(
      ['--api-url', 'http://localhost:8020', '--api-key', SECRET_KEY, '--out', 'types.d.ts'],
      { ...h.deps, fetchImpl }
    );
    expect(code).toBe(0);
    expect(h.written).toHaveLength(1);
    expect(h.written[0].content).toContain('export interface PostFields');
    expect(h.outLines[0]).toContain('wrote 1 content type(s)');
  });

  it('uses env vars as fallback', async () => {
    const h = harness();
    const fetchImpl = mockFetch(200, []);
    const code = await run([], {
      ...h.deps,
      fetchImpl,
      env: {
        MDHAPS_API_URL: 'http://localhost:8020',
        MDHAPS_API_KEY: SECRET_KEY,
      } as NodeJS.ProcessEnv,
    });
    expect(code).toBe(0);
  });

  it('fails with exit 1 and a clean message on 401, without leaking the key', async () => {
    const h = harness();
    const fetchImpl = mockFetch(401, { detail: 'invalid api key' });
    const code = await run(['--api-url', 'http://localhost:8020', '--api-key', SECRET_KEY], {
      ...h.deps,
      fetchImpl,
    });
    expect(code).toBe(1);
    const stderrText = h.errLines.join('\n');
    expect(stderrText).toContain('Authentication failed (401)');
    expect(stderrText).not.toContain(SECRET_KEY);
    expect(h.written).toHaveLength(0);
  });

  it('fails cleanly when the API is unreachable', async () => {
    const h = harness();
    const fetchImpl = vi.fn(async () => {
      throw new Error('connect ECONNREFUSED');
    }) as unknown as typeof fetch;
    const code = await run(['--api-url', 'http://localhost:8020', '--api-key', SECRET_KEY], {
      ...h.deps,
      fetchImpl,
    });
    expect(code).toBe(1);
    expect(h.errLines.join('\n')).toContain('Cannot reach the MDHAPS API');
    expect(h.errLines.join('\n')).not.toContain(SECRET_KEY);
  });

  it('fails when api url or key are missing', async () => {
    const h = harness();
    expect(await run([], h.deps)).toBe(1);
    expect(h.errLines[0]).toContain('Missing API URL');
    const h2 = harness();
    expect(await run(['--api-url', 'http://x'], h2.deps)).toBe(1);
    expect(h2.errLines[0]).toContain('Missing API key');
  });

  it('never writes the api key into output or the generated file', async () => {
    const h = harness();
    const fetchImpl = mockFetch(200, [{ id: '1', name: 'post', fields: [] }]);
    await run(['--api-url', 'http://localhost:8020', '--api-key', SECRET_KEY], {
      ...h.deps,
      fetchImpl,
    });
    const all = [...h.outLines, ...h.errLines, ...h.written.map((w) => w.content)].join('\n');
    expect(all).not.toContain(SECRET_KEY);
  });

  it('--help exits 0', async () => {
    const h = harness();
    expect(await run(['--help'], h.deps)).toBe(0);
    expect(h.outLines[0]).toContain('mdhaps-codegen');
  });
});

describe('fetchContentTypes', () => {
  it('normalizes a trailing /api in the base url', async () => {
    const fetchImpl = mockFetch(200, []);
    await fetchContentTypes('http://localhost:8020/api/', SECRET_KEY, fetchImpl);
    expect(vi.mocked(fetchImpl)).toHaveBeenCalledWith(
      'http://localhost:8020/api/content-types',
      expect.objectContaining({ headers: expect.objectContaining({ 'X-API-Key': SECRET_KEY }) })
    );
  });

  it('throws CodegenError on non-json responses', async () => {
    const fetchImpl = mockFetch(200, '<html>nope</html>');
    await expect(fetchContentTypes('http://x', 'k', fetchImpl)).rejects.toBeInstanceOf(
      CodegenError
    );
  });

  it('throws CodegenError on non-array responses', async () => {
    const fetchImpl = mockFetch(200, { items: [] });
    await expect(fetchContentTypes('http://x', 'k', fetchImpl)).rejects.toBeInstanceOf(
      CodegenError
    );
  });
});

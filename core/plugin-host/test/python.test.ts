import { mkdtemp, mkdir, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';

import { describe, expect, it, vi } from 'vitest';

import { loadPlugins, parseManifest } from '../src/loader';
import { PluginRunner } from '../src/runner';

const options = { timeoutMs: 4000, apiOrigin: 'http://localhost', log: vi.fn() };
const request = {
  method: 'POST',
  path: '/estimate',
  body: { text: 'два слова' },
  headers: {},
  query: {},
};
const call = { slug: 'reading-time', settings: { wordsPerMinute: 1 } };

describe('Python plugins', () => {
  it('discovers the Python example, runs sync hooks, rejections and async routes', async () => {
    const loaded = await loadPlugins(path.resolve(__dirname, '../../../examples/plugins'));
    const example = loaded.find((p) => p.slug === call.slug);
    expect(example?.error).toBeUndefined();
    const runner = new PluginRunner(loaded, options);
    const draft = {
      contentType: 'post',
      fields: { body: '<b>два</b> слова' },
      meta: { custom: true },
    };
    const result = await runner.runBefore('content.beforeSave', [call], draft, {});
    expect(result).toMatchObject({
      ok: true,
      payload: { meta: { reading_minutes: 2, custom: true } },
    });
    expect(
      await runner.runBefore(
        'content.beforeSave',
        [{ ...call, settings: { maxWords: 1 } }],
        draft,
        {}
      )
    ).toMatchObject({
      ok: false,
      kind: 'rejected',
      message: 'This post exceeds the limit of 1 words.',
    });
    const response = await runner.runRoute(call, request, {});
    expect(response.status).toBe(200);
    expect(JSON.parse(response.body)).toEqual({ words: 2, minutes: 2 });
    expect((await runner.runRoute(call, { ...request, body: null }, {})).status).toBe(400);
    expect(() =>
      parseManifest({ slug: 'test', name: 'Test', version: '1', runtime: 'unknown' }, 'test')
    ).toThrow(/runtime/);
  }, 20000);

  it('proxies API calls, handles after hooks and isolates crashes and timeouts', async () => {
    const dir = await mkdtemp(path.join(tmpdir(), 'mdhaps-python-'));
    const plugin = path.join(dir, 'demo');
    const api = vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response('{"found":true}', {
        headers: { 'content-type': 'application/json' },
      })
    );
    try {
      await mkdir(plugin);
      await writeFile(
        path.join(plugin, 'plugin.json'),
        JSON.stringify({ slug: 'demo', name: 'Demo', version: '1', runtime: 'python' })
      );
      await writeFile(
        path.join(plugin, 'index.py'),
        `
import os, time
def after(payload, ctx):
    print("plugin diagnostic")
    assert "PLUGIN_HOST_SECRET" not in os.environ
    ctx.log.info("done")
def route(req, ctx):
    if req["body"] == "sleep":
        time.sleep(5)
    if req["body"] == "error":
        raise RuntimeError("private data")
    return {"body": ctx.api.fetch("/api/health")["body"]}
hooks = {"content.created": after}
routes = [{"method":"POST","path":"/estimate","auth":"editor","handler":route}]
`
      );
      const plugins = await loadPlugins(dir);
      const runner = new PluginRunner(plugins, options);
      const demo = { slug: 'demo' };
      expect(await runner.runAfter('content.created', [demo], {}, {})).toEqual([
        { slug: 'demo', ok: true },
      ]);
      expect(options.log).toHaveBeenCalledWith(expect.objectContaining({ message: 'done' }));
      expect(JSON.parse((await runner.runRoute(demo, request, { token: 'caller' })).body)).toEqual({
        found: true,
      });
      expect(new Headers(api.mock.calls[0][1]?.headers).get('Authorization')).toBe('Bearer caller');
      expect((await runner.runRoute(demo, { ...request, body: 'error' }, {})).status).toBe(500);
      expect(JSON.stringify(options.log.mock.calls)).not.toContain('private data');
      const impatient = new PluginRunner(plugins, { ...options, timeoutMs: 150 });
      expect((await impatient.runRoute(demo, { ...request, body: 'sleep' }, {})).status).toBe(500);
    } finally {
      api.mockRestore();
      // Windows can retain the worker's cwd briefly after the route times out.
      await rm(dir, { recursive: true, force: true, maxRetries: 10, retryDelay: 100 });
    }
  }, 20000);
});

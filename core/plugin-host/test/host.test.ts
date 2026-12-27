import { randomBytes } from 'node:crypto';
import fs from 'node:fs';
import type { AddressInfo } from 'node:net';
import path from 'node:path';

import { afterAll, beforeAll, describe, expect, it } from 'vitest';

import { loadPlugins, parseManifest } from '../src/loader';
import { PluginRunner } from '../src/runner';
import { createHostServer } from '../src/server';

const FIXTURES = path.join(__dirname, 'fixtures');
const SECRET = randomBytes(32).toString('hex');
const logs: Record<string, unknown>[] = [];

let runner: PluginRunner;

beforeAll(async () => {
  runner = new PluginRunner(await loadPlugins(FIXTURES), {
    apiOrigin: 'http://127.0.0.1:1',
    timeoutMs: 200,
    log: (entry) => logs.push(entry),
  });
});

const draft = (fields: Record<string, unknown>) => ({
  contentType: 'post',
  slug: 'hello',
  status: 'draft',
  fields,
  meta: null,
  isNew: true,
  previous: null,
});

describe('loading', () => {
  it('lists every folder with plugin.json, with load errors kept', () => {
    const bySlug = Object.fromEntries(runner.plugins.map((p) => [p.slug, p]));
    expect(Object.keys(bySlug)).toEqual([
      'bad-action',
      'bad-hook',
      'bad-manifest',
      'dead-action',
      'esm-plugin',
      'good',
      'slow',
    ]);
    expect(bySlug.good.error).toBeUndefined();
    expect(bySlug['esm-plugin'].error).toBeUndefined();
    expect(bySlug['bad-hook'].error).toMatch(/unknown hook "content.beforeSaev"/);
    expect(bySlug['bad-manifest'].error).toMatch(/must match the folder name/);
    expect(bySlug['bad-action'].error).toMatch(/adminActions\[0\]/);
    expect(bySlug['dead-action'].error).toMatch(
      /adminActions\[0\]: route "\/translate" is not declared as a POST route/
    );
  });
});

describe('admin action captions', () => {
  const manifest = (labels: unknown) => ({
    slug: 'captions',
    name: 'Captions',
    version: '1.0.0',
    adminActions: [
      {
        id: 'translate',
        label: 'AI translate',
        placement: 'translation-editor',
        route: '/translate',
        auth: 'editor',
        ...(labels === undefined ? {} : { labels }),
      },
    ],
  });

  it('keeps translations next to the default caption', () => {
    expect(parseManifest(manifest(undefined), 'captions').adminActions?.[0].labels).toBeUndefined();
    const labels = { ru: 'Перевести с ИИ', 'pt-BR': 'Traduzir com IA' };
    expect(parseManifest(manifest(labels), 'captions').adminActions?.[0].labels).toEqual(labels);
  });

  it('rejects captions that the admin could not show', () => {
    for (const labels of [['Ок'], 'Ок', null, { ru: '' }, { ru: 5 }, { 'Русский язык': 'Ок' }]) {
      expect(() => parseManifest(manifest(labels), 'captions')).toThrow(
        /adminActions\[0\]: labels/
      );
    }
  });
});

describe('plugin windows', () => {
  const manifest = (ui: unknown) => ({
    slug: 'window',
    name: 'Window',
    version: '1.0.0',
    adminActions: [
      { id: 'run', label: 'Run', placement: 'content-editor', route: '/run', auth: 'editor', ui },
    ],
  });
  const window = {
    title: { en: 'Window', ru: 'Окно' },
    fields: [
      {
        name: 'tone',
        label: 'Tone',
        type: 'select',
        default: 'plain',
        options: [{ value: 'plain', label: { en: 'Plain' } }],
      },
      { name: 'strict', label: 'Strict', type: 'checkbox', default: true },
    ],
    send: { text: 'selected-text', title: 'field:title' },
    requires: [{ field: 'body', type: 'richtext' }],
    result: {
      type: 'list',
      key: 'rows',
      item: '{field:path}: **{count}**',
      more: { key: 'truncated', text: 'First 100 rows.' },
    },
  };

  it('keeps the declared window', () => {
    expect(parseManifest(manifest(window), 'window').adminActions?.[0].ui).toEqual(window);
  });

  it.each([
    ['form', /ui must be an object/],
    [{ script: 'alert(1)' }, /ui\.script is not supported/],
    [{ title: { Русский: 'Окно' } }, /ui\.title/],
    [{ fields: [{ name: 'a b', label: 'A' }] }, /ui\.fields\[0\]\.name/],
    [
      {
        fields: [
          { name: 'a', label: 'A' },
          { name: 'a', label: 'B' },
        ],
      },
      /ui\.fields\[1\]\.name/,
    ],
    [{ fields: [{ name: 'a', label: 'A', type: 'html' }] }, /ui\.fields\[0\]\.type/],
    [{ fields: [{ name: 'a', label: 'A', type: 'select' }] }, /ui\.fields\[0\]\.options/],
    [
      { fields: [{ name: 'a', label: 'A', type: 'checkbox', default: 'yes' }] },
      /ui\.fields\[0\]\.default/,
    ],
    [{ send: { text: 'cookies' } }, /ui\.send\.text/],
    [{ requires: [{ type: 'richtext' }] }, /ui\.requires/],
    [{ result: { type: 'html', key: 'body' } }, /ui\.result\.type/],
    [
      { result: { type: 'copy', key: 'url', extension: 'md' } },
      /ui\.result\.extension is not supported/,
    ],
    [{ result: { type: 'download', key: 'file', extension: '../x' } }, /ui\.result\.extension/],
    [{ result: { type: 'list', key: 'rows', item: 'no values' } }, /ui\.result\.item/],
  ])('rejects %j', (ui, problem) => {
    expect(() => parseManifest(manifest(ui), 'window')).toThrow(problem);
  });

  it('has no window in the media library yet', () => {
    const data = manifest({});
    data.adminActions[0].placement = 'media-library';
    expect(() => parseManifest(data, 'window')).toThrow(/ui is not supported in the media library/);
  });

  it('accepts the windows of the bundled examples', () => {
    const root = path.join(__dirname, '../../../examples/plugins');
    const windows = fs
      .readdirSync(root)
      .map((slug) =>
        parseManifest(
          JSON.parse(fs.readFileSync(path.join(root, slug, 'plugin.json'), 'utf8')),
          slug
        )
      )
      .flatMap((m) => m.adminActions ?? [])
      .filter((action) => action.ui);
    expect(windows.length).toBeGreaterThanOrEqual(7);
  });
});

describe('before-hooks', () => {
  it('passes nested block values through the hook chain in their original order', async () => {
    const sections = [
      { type: 'hero', title: 'Welcome' },
      { type: 'grid', cards: [{ link: { label: 'Read more', url: '/blog' } }] },
    ];
    const result = await runner.runBefore(
      'content.beforeSave',
      [{ slug: 'good' }, { slug: 'esm-plugin' }],
      draft({ title: 'Home', sections }),
      {}
    );
    expect(result.ok && result.payload.fields).toEqual({
      title: '[good] Home',
      sections,
      esm: true,
    });
  });

  it('chains plugins and lets them change fields but not the slug', async () => {
    const result = await runner.runBefore(
      'content.beforeSave',
      [{ slug: 'good' }, { slug: 'esm-plugin' }],
      draft({ title: 'Hi' }),
      {}
    );
    expect(result).toEqual({
      ok: true,
      payload: { ...draft({ title: '[good] Hi', esm: true }) },
    });
  });

  it('passes saved settings over the schema defaults', async () => {
    const result = await runner.runBefore(
      'content.beforeSave',
      [{ slug: 'good', settings: { prefix: '>>' } }],
      draft({ title: 'Hi' }),
      {}
    );
    expect(result.ok && result.payload.fields).toEqual({ title: '>> Hi' });
  });

  it('stops on ctx.reject with the plugin message', async () => {
    const result = await runner.runBefore(
      'content.beforeSave',
      [{ slug: 'good' }],
      draft({ title: 'forbidden' }),
      {}
    );
    expect(result).toEqual({
      ok: false,
      kind: 'rejected',
      plugin: 'good',
      message: 'Title "forbidden" is not allowed',
    });
  });

  it('reports a crash or a timeout as a failure', async () => {
    const crashed = await runner.runBefore(
      'content.beforeSave',
      [{ slug: 'good' }],
      draft({ title: 'crash' }),
      {}
    );
    expect(crashed).toMatchObject({ ok: false, kind: 'failed', plugin: 'good', message: 'boom' });

    const slow = await runner.runBefore('content.beforeSave', [{ slug: 'slow' }], draft({}), {});
    expect(slow).toMatchObject({
      ok: false,
      kind: 'failed',
      plugin: 'slow',
      message: 'timed out after 200 ms',
    });
  });

  it('refuses plugins that are missing or failed to load', async () => {
    const missing = await runner.runBefore('content.beforeSave', [{ slug: 'nope' }], draft({}), {});
    expect(missing).toMatchObject({
      ok: false,
      kind: 'failed',
      message: 'plugin "nope" is not installed',
    });
    const broken = await runner.runBefore(
      'content.beforeSave',
      [{ slug: 'bad-hook' }],
      draft({}),
      {}
    );
    expect(broken).toMatchObject({ ok: false, kind: 'failed', plugin: 'bad-hook' });
  });

  it('beforeDelete can refuse', async () => {
    const result = await runner.runBefore(
      'content.beforeDelete',
      [{ slug: 'good' }],
      { fields: { locked: true } },
      {}
    );
    expect(result).toMatchObject({ ok: false, kind: 'rejected', message: 'locked' });
  });
});

describe('after-hooks', () => {
  it('reports failures instead of throwing', async () => {
    const results = await runner.runAfter(
      'content.published',
      [{ slug: 'good' }, { slug: 'esm-plugin' }],
      {},
      {}
    );
    expect(results).toEqual([{ slug: 'good', ok: false, error: 'after-hook failure' }]);
  });
});

describe('HTTP server', () => {
  let base: string;
  const server = createHostServer(() => runner, SECRET);

  beforeAll(async () => {
    await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));
    base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  });
  afterAll(() => {
    server.close();
  });

  const post = (url: string, body: unknown, secret = SECRET) =>
    fetch(`${base}${url}`, {
      method: 'POST',
      headers: { 'content-type': 'application/json', 'x-plugin-host-secret': secret },
      body: JSON.stringify(body),
    });

  it('needs the shared secret, except for /health', async () => {
    expect((await fetch(`${base}/health`)).status).toBe(200);
    expect((await fetch(`${base}/plugins`)).status).toBe(401);
    expect(
      (await post('/hooks/content.beforeSave', { plugins: [] }, randomBytes(32).toString('hex')))
        .status
    ).toBe(401);
  });

  it('describes plugins without their code', async () => {
    const res = await fetch(`${base}/plugins`, { headers: { 'x-plugin-host-secret': SECRET } });
    const good = (await res.json()).find((p: { slug: string }) => p.slug === 'good');
    expect(good).toMatchObject({
      name: 'Good plugin',
      version: '1.2.0',
      hooks: ['content.beforeSave', 'content.beforeDelete', 'content.published'],
      routes: [
        { method: 'GET', path: '/hello/:name', auth: 'public' },
        { method: 'POST', path: '/echo', auth: 'user' },
        { method: 'GET', path: '/text', auth: 'public' },
        { method: 'GET', path: '/broken', auth: 'public' },
        { method: 'POST', path: '/translate', auth: 'editor' },
      ],
      contentTypes: [{ name: 'product' }],
      fields: { post: [{ name: 'subtitle' }] },
      adminActions: [
        {
          id: 'translate',
          label: 'AI translate',
          placement: 'translation-editor',
          route: '/translate',
          auth: 'editor',
        },
      ],
      error: null,
    });
  });

  it('runs hooks', async () => {
    const res = await post('/hooks/content.beforeSave', {
      plugins: [{ slug: 'good' }],
      payload: draft({ title: 'x' }),
    });
    expect(await res.json()).toMatchObject({
      ok: true,
      payload: { fields: { title: '[good] x' } },
    });
    expect((await post('/hooks/content.whatever', { plugins: [] })).status).toBe(404);
  });

  it('runs routes with params, JSON, text and hidden errors', async () => {
    const user = { id: 'u1', email: 'a@b.c', role: 'admin' };
    const call = (method: string, routePath: string, body: unknown = null) =>
      post('/routes/good', {
        request: { method, path: routePath, query: { a: '1' }, body },
        user,
      }).then((r) => r.json());

    expect(await call('GET', '/hello/world')).toEqual({
      status: 200,
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ hello: 'world', user, q: { a: '1' } }),
    });
    expect(await call('POST', '/echo', { n: 1 })).toMatchObject({
      status: 201,
      headers: { 'x-test': 'yes' },
      body: '{"n":1}',
    });
    expect(await call('GET', '/text')).toMatchObject({
      headers: { 'content-type': 'application/xml' },
      body: '<ok/>',
    });

    const broken = await call('GET', '/broken');
    expect(broken).toMatchObject({ status: 500, body: '{"detail":"Plugin error"}' });
    expect(logs.some((l) => l.message === 'secret internals')).toBe(true);

    expect(await call('GET', '/missing')).toMatchObject({ status: 404 });
    expect(await call('DELETE', '/echo')).toMatchObject({ status: 404 });
  });
});

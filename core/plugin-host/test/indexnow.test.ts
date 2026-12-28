import { createRequire } from 'node:module';

import { afterEach, beforeEach, expect, it, vi } from 'vitest';

const plugin = createRequire(import.meta.url)('../../../examples/plugins/indexnow/index.js');
const settings = {
  siteUrl: 'https://example.com/',
  key: 'abcdef-123',
  endpoint: 'https://search.test/indexnow',
};
const fetchMock = vi.fn();
let n = 0;

const post = (status = 'published', extra = {}) => ({
  content_type_id: 'post',
  slug: `запись ${++n}`,
  status,
  fields: { title: 'Secret', body: 'Secret' },
  ...extra,
});
const run = (hook: string, content: unknown, s: unknown = settings) =>
  plugin.hooks[hook](content, { settings: s });

beforeEach(() => {
  fetchMock.mockReset().mockResolvedValue(new Response(null, { status: 202 }));
  vi.stubGlobal('fetch', fetchMock);
});
afterEach(() => {
  vi.unstubAllGlobals();
});

it('sends only the page address for published, updated, unpublished and deleted posts', async () => {
  await run('content.published', post());
  await run('content.updated', post());
  await run('content.unpublished', post('draft'));
  await run('content.deleted', post());
  expect(fetchMock).toHaveBeenCalledTimes(4);
  const [url, init] = fetchMock.mock.calls[0];
  expect(url).toBe('https://search.test/indexnow');
  expect(init.method).toBe('POST');
  expect(JSON.parse(init.body)).toEqual({
    host: 'example.com',
    key: 'abcdef-123',
    urlList: [`https://example.com/blog/${encodeURIComponent(`запись ${n - 3}`)}`],
  });
});

it('never sends drafts or other content types', async () => {
  await run('content.updated', post('draft'));
  await run('content.deleted', post('draft'));
  await run('content.published', post('published', { content_type_id: 'page' }));
  expect(fetchMock).not.toHaveBeenCalled();
});

it.each([
  {},
  { siteUrl: 'https://example.com' },
  { key: 'abcdef-123' },
  { ...settings, key: 'short' },
  { ...settings, key: 'bad key 123' },
  { ...settings, siteUrl: 'ftp://example.com' },
  { ...settings, siteUrl: 'https://user:pw@example.com' },
  { ...settings, siteUrl: 'https://example.com/?a=1' },
  { ...settings, endpoint: 'not a url' },
  { ...settings, endpoint: '' },
])('sends nothing with settings %j', async (incomplete) => {
  await run('content.published', post(), incomplete);
  expect(fetchMock).not.toHaveBeenCalled();
  expect(plugin.routes[0].handler({}, { settings: incomplete }).status).toBe(404);
});

it('sends a publishing save once but still reports a later unpublish', async () => {
  const content = post();
  await run('content.updated', content);
  await run('content.published', content);
  expect(fetchMock).toHaveBeenCalledTimes(1);
  await run('content.unpublished', { ...content, status: 'draft' });
  expect(fetchMock).toHaveBeenCalledTimes(2);
});

it('reports a republish that follows an unpublish at once', async () => {
  const content = post();
  await run('content.published', content);
  await run('content.unpublished', { ...content, status: 'draft' });
  await run('content.published', content);
  expect(fetchMock).toHaveBeenCalledTimes(3);
});

it('reports the public address, not the draft one, when a save renames and unpublishes', async () => {
  await run(
    'content.unpublished',
    post('draft', { slug: 'secret-draft', previous_slug: 'public' })
  );
  expect(fetchMock).toHaveBeenCalledTimes(1);
  expect(JSON.parse(fetchMock.mock.calls[0][1].body).urlList).toEqual([
    'https://example.com/blog/public',
  ]);
});

it('reports a refusal without the key and does not repeat it for the same save', async () => {
  fetchMock.mockResolvedValueOnce(new Response(null, { status: 403 }));
  const content = post();
  await expect(run('content.updated', content)).rejects.toThrow('IndexNow answered 403');
  await run('content.published', content);
  expect(fetchMock).toHaveBeenCalledTimes(1);
});

it('serves the configured key for a proxy rule', () => {
  expect(plugin.routes[0].handler({}, { settings }).body).toBe('abcdef-123');
});

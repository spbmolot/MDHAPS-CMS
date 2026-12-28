import { createRequire } from 'node:module';

import { expect, it } from 'vitest';

const plugin = createRequire(import.meta.url)('../../../examples/plugins/json-feed/index.js');

const run = (settings: Record<string, unknown>, reply: () => Response) =>
  plugin.routes[0].handler({}, { settings, api: { fetch: async () => reply() } });

const list = (items: unknown[]) => () => Response.json({ data: { postList: { items } } });

it('serves JSON Feed 1.1 items as plain text and never serializes drafts returned by the API', async () => {
  const result = await run(
    { siteUrl: 'https://example.com/', title: ' News ', feedUrl: 'https://example.com/feed.json' },
    list([
      {
        id: 'post-1',
        slug: 'привет мир',
        status: 'published',
        publishedAt: '2026-01-02 03:04:05',
        fieldsJson: {
          title: 'Tom & <Jerry>',
          excerpt: 'Short',
          body:
            '<h2>Head</h2><p>One &lt;two&gt;&nbsp;&#128640; <strong>bo</strong>ld<em>.</em>\n next</p>' +
            '<script>alert(1)</script><pre><code>  if (a) {\n\n    b();\n  }</code></pre><ul><li>x</li><li>y</li></ul><p>left<img src="a.png" alt="">right <img src="b.png"> end</p>',
        },
      },
      { slug: 'untitled', status: 'published', publishedAt: null, fieldsJson: null },
      { slug: 'private', status: 'draft', publishedAt: null, fieldsJson: { title: 'private' } },
    ])
  );
  expect(result.headers['Content-Type']).toBe('application/feed+json; charset=utf-8');
  expect(result.body).not.toContain('private');
  const url = 'https://example.com/blog/%D0%BF%D1%80%D0%B8%D0%B2%D0%B5%D1%82%20%D0%BC%D0%B8%D1%80';
  expect(JSON.parse(result.body)).toEqual({
    version: 'https://jsonfeed.org/version/1.1',
    title: 'News',
    home_page_url: 'https://example.com/blog',
    feed_url: 'https://example.com/feed.json',
    items: [
      {
        id: 'post-1',
        url,
        title: 'Tom & <Jerry>',
        content_text:
          'Head\nOne <two> 🚀 bold. next\n  if (a) {\n\n    b();\n  }\nx\ny\nleft right end',
        summary: 'Short',
        date_published: '2026-01-02T03:04:05.000Z',
      },
      {
        id: 'https://example.com/blog/untitled',
        url: 'https://example.com/blog/untitled',
        title: 'untitled',
        content_text: 'untitled',
      },
    ],
  });
});

it('returns a valid empty feed when nothing is published', async () => {
  const result = await run({ siteUrl: 'https://example.com' }, list([]));
  expect(JSON.parse(result.body)).toEqual({
    version: 'https://jsonfeed.org/version/1.1',
    title: 'Latest posts',
    home_page_url: 'https://example.com/blog',
    items: [],
  });
});

it('answers 503 for missing or unsafe addresses and 502 when posts cannot be loaded', async () => {
  for (const siteUrl of [
    undefined,
    '',
    'example.com',
    'ftp://example.com',
    'https://u:p@example.com',
    'https://example.com/?a=1',
  ]) {
    expect((await run({ siteUrl }, list([]))).status).toBe(503);
  }
  expect(
    (await run({ siteUrl: 'https://example.com', feedUrl: 'javascript:alert(1)' }, list([]))).status
  ).toBe(503);
  const site = { siteUrl: 'https://example.com' };
  expect((await run(site, () => new Response('', { status: 500 }))).status).toBe(502);
  expect((await run(site, () => Response.json({ errors: [{ message: 'x' }] }))).status).toBe(502);
});

import { createRequire } from 'node:module';

import { expect, it } from 'vitest';

const plugin = createRequire(import.meta.url)('../../../examples/plugins/atom/index.js');

const feed = (settings: object, items: object[] | null) =>
  plugin.routes[0].handler(
    {},
    {
      settings,
      api: {
        fetch: async () =>
          items
            ? Response.json({ data: { postList: { items } } })
            : new Response('', { status: 500 }),
      },
    }
  );

it('serves Atom 1.0 entries and never serializes drafts returned by the API', async () => {
  const result = await feed(
    {
      siteUrl: 'https://example.com/',
      title: 'News & "more"',
      feedUrl: 'https://api.example.com/api/ext/atom/feed.xml?a=1&b=2',
    },
    [
      {
        id: '0F8FAD5B-D9CB-469F-A165-70867728950E',
        slug: 'first post',
        title: 'A <b> & c',
        status: 'published',
        publishedAt: '2026-01-02 03:04:05',
        updatedAt: '2026-01-03T00:00:00+00:00',
      },
      {
        id: 'b',
        slug: 'untitled',
        title: null,
        status: 'published',
        publishedAt: null,
        updatedAt: null,
      },
      {
        id: 'c',
        slug: 'private',
        title: 'private',
        status: 'draft',
        publishedAt: null,
        updatedAt: null,
      },
    ]
  );
  expect(result.headers['Content-Type']).toBe('application/atom+xml; charset=utf-8');
  expect(result.body).toContain('<feed xmlns="http://www.w3.org/2005/Atom">');
  expect(result.body).toContain('<title>News &amp; &quot;more&quot;</title>');
  expect(result.body).toContain('<author><name>News &amp; &quot;more&quot;</name></author>');
  expect(result.body).toContain(
    '<link rel="self" type="application/atom+xml" href="https://api.example.com/api/ext/atom/feed.xml?a=1&amp;b=2"/>'
  );
  expect(result.body).toContain('<title>A &lt;b&gt; &amp; c</title>');
  expect(result.body).toContain(
    '<link rel="alternate" href="https://example.com/blog/first%20post"/>'
  );
  // The entry id survives a slug change.
  expect(result.body).toContain('<id>urn:uuid:0f8fad5b-d9cb-469f-a165-70867728950e</id>');
  expect(result.body).toContain('<published>2026-01-02T03:04:05.000Z</published>');
  // The feed is as fresh as its most recently changed entry.
  expect(result.body.match(/<updated>2026-01-03T00:00:00.000Z<\/updated>/g)).toHaveLength(2);
  expect(result.body).toContain('<title>untitled</title>');
  expect(result.body).not.toContain('private');
});

it('stays a valid empty feed without posts', async () => {
  const result = await feed({ siteUrl: 'https://example.com' }, []);
  expect(result.body).toContain('<title>Latest posts</title>');
  expect(result.body).toMatch(/<updated>\d{4}-[^<]+Z<\/updated>/);
  expect(result.body).not.toContain('<entry>');
  expect(result.body).not.toContain('rel="self"');
});

it('refuses missing or unsafe site URLs and reports API failures', async () => {
  for (const siteUrl of [
    undefined,
    '',
    'ftp://example.com',
    'https://u:p@example.com',
    'https://example.com/?q=1',
  ]) {
    expect((await feed({ siteUrl }, [])).status).toBe(503);
  }
  expect((await feed({ siteUrl: 'https://example.com' }, null)).status).toBe(502);
});

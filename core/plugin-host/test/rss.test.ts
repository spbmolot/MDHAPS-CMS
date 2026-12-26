import { createRequire } from 'node:module';

import { expect, it } from 'vitest';

const plugin = createRequire(import.meta.url)('../../../examples/plugins/rss/index.js');

it('uses the slug for a missing title and never serializes drafts returned by the API', async () => {
  const items = [
    { slug: 'untitled', title: null, status: 'published', publishedAt: null },
    { slug: 'private', title: 'private', status: 'draft', publishedAt: null },
  ];
  const result = await plugin.routes[0].handler(
    {},
    {
      settings: { siteUrl: 'https://example.com' },
      api: { fetch: async () => Response.json({ data: { postList: { items } } }) },
    }
  );
  expect(result.body).toContain('<title>untitled</title>');
  expect(result.body).not.toContain('private');
});

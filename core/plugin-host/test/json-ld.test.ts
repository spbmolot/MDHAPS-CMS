import { createRequire } from 'node:module';

import { expect, it } from 'vitest';

const plugin = createRequire(import.meta.url)('../../../examples/plugins/json-ld/index.js');

const post = {
  slug: 'hello world',
  status: 'published',
  published_at: '2026-01-02T03:04:05',
  updated_at: '2026-02-03T04:05:06+00:00',
  fields: {
    title: ' Tom & </script><b>Jerry</b> ',
    excerpt: 'Short',
    author: 'Ann',
    featured_image: '/uploads/cover.png',
  },
};

type Api = Record<string, unknown>;

async function call(
  api: Api,
  settings: Record<string, unknown> = { siteUrl: 'https://example.com/' },
  query: Record<string, string> = {},
  slug = 'hello world'
) {
  const paths: string[] = [];
  const result = await plugin.routes[0].handler(
    { params: { slug }, query },
    {
      settings,
      api: {
        fetch: async (path: string) => {
          paths.push(path);
          return path in api
            ? Response.json(api[path])
            : Response.json({ detail: 'Not found' }, { status: 404 });
        },
      },
    }
  );
  return { ...result, paths };
}

const content = '/api/content/post/hello%20world';

it('describes a published post as a schema.org Article that is safe inside a script element', async () => {
  const result = await call(
    { [content]: post },
    { siteUrl: 'https://example.com/', publisher: 'ACME' }
  );
  expect(result.status).toBeUndefined();
  expect(result.headers['Content-Type']).toContain('application/ld+json');
  expect(result.body).not.toMatch(/[<>&]/);
  expect(JSON.parse(result.body)).toEqual({
    '@context': 'https://schema.org',
    '@type': 'Article',
    mainEntityOfPage: { '@type': 'WebPage', '@id': 'https://example.com/blog/hello%20world' },
    url: 'https://example.com/blog/hello%20world',
    headline: 'Tom & </script><b>Jerry</b>',
    description: 'Short',
    image: ['https://example.com/uploads/cover.png'],
    datePublished: '2026-01-02T03:04:05.000Z',
    dateModified: '2026-02-03T04:05:06.000Z',
    author: { '@type': 'Person', name: 'Ann' },
    publisher: { '@type': 'Organization', name: 'ACME' },
  });
});

it('omits what the post does not have and keeps an external image address', async () => {
  const bare = {
    slug: 'bare',
    status: 'published',
    published_at: null,
    updated_at: 'x',
    fields: {},
  };
  expect(
    JSON.parse((await call({ '/api/content/post/bare': bare }, undefined, {}, 'bare')).body)
  ).toEqual({
    '@context': 'https://schema.org',
    '@type': 'Article',
    mainEntityOfPage: { '@type': 'WebPage', '@id': 'https://example.com/blog/bare' },
    url: 'https://example.com/blog/bare',
    headline: 'bare',
  });
  for (const [featured_image, image] of [
    ['https://cdn.example.org/a.png', ['https://cdn.example.org/a.png']],
    ['javascript:alert(1)', undefined],
  ]) {
    const result = await call({ [content]: { ...post, fields: { featured_image } } });
    expect(JSON.parse(result.body).image).toEqual(image);
  }
});

it('never serializes a draft the API returns to an editor', async () => {
  const result = await call({ [content]: { ...post, status: 'draft' } });
  expect(result.status).toBe(404);
  expect(JSON.stringify(result.body)).not.toContain('Jerry');
  expect((await call({})).status).toBe(404);
});

it('uses a published translation and the language prefix of the site', async () => {
  const translation = '/api/i18n/content/post/hello%20world/translations/ru';
  const fields = { title: 'Привет', excerpt: '' };
  const translated = await call(
    { [content]: post, [translation]: { status: 'published', fields } },
    undefined,
    { locale: 'ru' }
  );
  expect(JSON.parse(translated.body)).toMatchObject({
    url: 'https://example.com/ru/blog/hello%20world',
    headline: 'Привет',
    description: 'Short',
    inLanguage: 'ru',
  });

  const draft = await call(
    { [content]: post, [translation]: { status: 'draft', fields } },
    undefined,
    { locale: 'ru' }
  );
  expect(draft.body).not.toContain('Привет');
  expect(JSON.parse(draft.body)).toMatchObject({
    headline: 'Tom & </script><b>Jerry</b>',
    inLanguage: 'en',
  });

  const english = '/api/i18n/content/post/hello%20world/translations/en';
  const original = await call(
    { [content]: post, [english]: { status: 'published', fields: { title: 'Hello' } } },
    undefined,
    { locale: 'en' }
  );
  expect(original.paths).toEqual([content, english]);
  expect(JSON.parse(original.body)).toMatchObject({
    url: 'https://example.com/blog/hello%20world',
    headline: 'Hello',
    inLanguage: 'en',
  });

  const untranslated = await call({ [content]: post }, undefined, { locale: 'en' });
  expect(JSON.parse(untranslated.body)).toMatchObject({
    headline: 'Tom & </script><b>Jerry</b>',
    inLanguage: 'en',
  });
});

it.each([
  undefined,
  '',
  'example.com',
  'ftp://example.com',
  'https://a:b@example.com',
  'https://example.com/?a=1',
])('answers 503 without calling the API when the site URL is %s', async (siteUrl) => {
  const result = await call({ [content]: post }, { siteUrl });
  expect(result.status).toBe(503);
  expect(result.paths).toEqual([]);
});

it('rejects a malformed locale and reports an API failure', async () => {
  expect((await call({ [content]: post }, undefined, { locale: '../x' })).status).toBe(400);
  expect((await call({ [content]: 'oops' })).status).toBe(502);
});

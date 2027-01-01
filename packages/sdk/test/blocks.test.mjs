import assert from 'node:assert/strict';
import { test } from 'node:test';

import { createClient } from '@mdhaps/sdk';
import { getContentBySlug, getContentPreview } from '@mdhaps/sdk/server';

const apiUrl = 'https://cms.example.test/api';
const sections = [
  { type: 'hero', title: 'Hello' },
  { type: 'grid', cards: [{ link: { label: 'Blog', href: '/blog' } }] },
];

test('schema methods preserve plugin block definitions and limits', async (t) => {
  const children = [{ name: 'title', label: 'Title', type: 'text' }];
  const schema = {
    name: 'page',
    fields: [
      {
        name: 'sections',
        type: 'blocks',
        source: 'layout',
        block_types: [{ name: 'hero', label: 'Hero', children }],
        maxItems: 12,
      },
    ],
  };
  t.mock.method(globalThis, 'fetch', async (req) => {
    assert.equal(req.headers.get('authorization'), 'Bearer test');
    if (req.url === apiUrl + '/content-types') return Response.json([schema]);
    assert.equal(req.url, apiUrl + '/content-types/page');
    return Response.json(schema);
  });
  const client = createClient({ apiUrl, accessToken: 'test' });
  assert.deepEqual(await client.getContentTypes(), [schema]);
  assert.deepEqual(await client.getContentType('page'), schema);
});

test('writes keep the full ordered value and version of an edited block list', async (t) => {
  t.mock.method(globalThis, 'fetch', async (req) => {
    const body = await req.json();
    if (req.method === 'POST') {
      assert.equal(body.content_type_id, 'page');
    } else {
      assert.equal(req.method, 'PUT');
      assert.equal(body.expected_version, 1);
    }
    return Response.json(body);
  });
  const client = createClient({ apiUrl });
  const page = await client.createContent('page', { slug: 'home', fields: { sections } });
  assert.deepEqual(page.fields.sections, sections);
  const reordered = [...sections].reverse();
  const updated = await client.updateContent('page', 'home', {
    expected_version: 1,
    fields: { sections: reordered },
  });
  assert.deepEqual(updated.fields.sections, reordered);
});

test('server reads and uncached preview preserve nested fields', async (t) => {
  t.mock.method(globalThis, 'fetch', async (url, init) => {
    if (url.includes('draft_token')) assert.equal(init.cache, 'no-store');
    return Response.json({ fields: { sections } });
  });
  const published = await getContentBySlug('page', 'home', { apiUrl });
  const draft = await getContentPreview('page', 'home', 'test', { apiUrl });
  assert.deepEqual(published.fields.sections, sections);
  assert.deepEqual(draft.fields.sections, sections);
});

test('include a single translation only when requested and retain the content tags', async (t) => {
  const observed = [];
  const published_translation = {
    locale_code: 'fr',
    fields: { title: 'Exemple' },
    meta: null,
    status: 'published',
  };
  t.mock.method(globalThis, 'fetch', async (url, init) => {
    observed.push([url, init.next.tags]);
    return Response.json({ fields: {}, published_translation });
  });
  const config = { apiUrl, revalidate: 60 };
  const translated = await getContentBySlug('post', 'news', config, 'fr');
  assert.deepEqual(translated.published_translation, published_translation);
  await getContentBySlug('post', 'news', config);
  await getContentBySlug('post', 'news', config, 'ru&require_preview=true');
  const tags = ['content-post-news', 'content-post', 'content'];
  assert.deepEqual(observed, [
    [apiUrl + '/content/post/news?include_translation=fr', tags],
    [apiUrl + '/content/post/news', tags],
    [apiUrl + '/content/post/news?include_translation=ru%26require_preview%3Dtrue', tags],
  ]);
});

test('long slugs keep shared cache tags without truncating the detail tag', async (t) => {
  const observed = [];
  t.mock.method(globalThis, 'fetch', async (url, init) => {
    observed.push(init.next.tags);
    return Response.json({ fields: {} });
  });
  const prefix = 'content-page-';
  const fits = 'a'.repeat(256 - prefix.length);
  for (const slug of [fits, fits + 'b', fits.slice(1) + '🌐', 'a'.repeat(255)]) {
    await getContentBySlug('page', slug, { apiUrl });
  }
  const parents = ['content-page', 'content'];
  assert.deepEqual(observed, [[prefix + fits, ...parents], parents, parents, parents]);
});

test('look up image metadata by path and clear the focal point explicitly', async (t) => {
  const paths = ['/uploads/scans/a.png', '/uploads/旅/b.webp'];
  t.mock.method(globalThis, 'fetch', async (req) => {
    if (req.method === 'PUT') {
      assert.equal(req.url, apiUrl + '/media/asset');
      assert.deepEqual(await req.json(), { focal_point: null });
      return Response.json({ id: 'asset', focal_point: null });
    }
    const url = new URL(req.url);
    assert.equal(url.pathname, '/api/media/variants');
    assert.deepEqual(url.searchParams.getAll('url'), paths);
    return Response.json({ [paths[0]]: { focal_point: { x: 0, y: 1 } } });
  });
  const client = createClient({ apiUrl });
  assert.deepEqual(await client.getMediaVariants([]), {});
  const data = await client.getMediaVariants([...paths, paths[0]]);
  assert.equal(data[paths[0]].focal_point.y, 1);
  assert.equal((await client.updateMedia('asset', { focal_point: null })).focal_point, null);
});

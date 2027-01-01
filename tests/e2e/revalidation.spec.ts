import { randomUUID } from 'node:crypto';
import { createRequire } from 'node:module';
import { join } from 'node:path';
import { mock } from 'node:test';

import { expect, test } from '@playwright/test';

import { POST, PUT } from '../../themes/default/app/api/revalidate/route';

// Exercise the actual route without an HTTP server so even a client disconnect
// can be checked for a response, side effects and log content.
const theme = createRequire(join(__dirname, '../../themes/default/package.json'));
const cache = theme('next/cache') as {
  revalidateTag: (tag: string, options: { expire: number }) => void;
  revalidatePath: (path: string, scope?: string) => void;
};
const key = randomUUID();
const original = process.env.REVALIDATE_SECRET;
const calls: unknown[][] = [];
const logs: unknown[][] = [];
type RouteRequest = Parameters<typeof PUT>[0];

function request(query = '', header: string = key, json = '') {
  const url = new URL('http://127.0.0.1/api/revalidate' + query);
  const req = new Request(url, {
    method: json ? 'PUT' : 'POST',
    headers: header ? { 'x-revalidate-secret': header } : {},
    body: json || undefined,
  });
  return Object.assign(req, { nextUrl: url }) as unknown as RouteRequest;
}

function put(value: unknown, header?: string, query?: string) {
  return PUT(request(query, header, JSON.stringify(value)));
}

test.beforeEach(() => {
  process.env.REVALIDATE_SECRET = key;
  calls.length = 0;
  logs.length = 0;
  mock.method(cache, 'revalidateTag', (...args: unknown[]) => {
    calls.push(['tag', ...args]);
  });
  mock.method(cache, 'revalidatePath', (...args: unknown[]) => {
    calls.push(['path', ...args]);
  });
  mock.method(console, 'error', (...args: unknown[]) => {
    logs.push(args);
  });
});

test.afterEach(() => {
  mock.reset();
  if (original === undefined) delete process.env.REVALIDATE_SECRET;
  else process.env.REVALIDATE_SECRET = original;
});

test('broken connections and malformed JSON do not invalidate content or log errors', async () => {
  for (const body of ['{', 'null', '42', '[]', 'false', '"text"', '  ']) {
    expect((await PUT(request('', key, body))).status).toBe(400);
  }
  for (const reason of [
    new Error('aborted'),
    new DOMException('cancelled', 'AbortError'),
    Object.assign(new Error('connection reset'), { code: 'ECONNRESET' }),
  ]) {
    const req = request('', key, '{}');
    req.json = async () => {
      throw reason;
    };
    expect((await PUT(req)).status).toBe(400);
  }
  const cancelled = request('', key, '{"type":"tag","value":"content"}');
  Object.defineProperty(cancelled, 'signal', { value: AbortSignal.abort() });
  expect((await PUT(cancelled)).status).toBe(400);
  expect(calls).toEqual([]);
  expect(logs).toEqual([]);
});

test('authentication rejects non-strings and never falls back past a wrong credential', async () => {
  const op = { type: 'tag', value: 'content' };
  for (const secret of [{}, [key], null, 7, '', false]) {
    expect((await put({ ...op, secret }, '')).status).toBe(401);
  }
  expect((await put({ ...op, secret: key }, 'wrong', '?secret=' + key)).status).toBe(401);
  expect((await put({ ...op, secret: key }, '', '?secret=wrong')).status).toBe(401);
  expect((await POST(request('?type=all', ''))).status).toBe(401);
  delete process.env.REVALIDATE_SECRET;
  expect((await put(op)).status).toBe(503);
  expect((await POST(request('?type=all'))).status).toBe(503);
  expect(calls).toEqual([]);
  expect(logs).toEqual([]);
});

test('revalidation rejects invalid tags and local paths before applying a whole batch', async () => {
  for (const value of ['', ' ', 'bad\nvalue', {}, false, null, 5, ['wrong']]) {
    for (const type of ['tag', 'path']) expect((await put({ type, value })).status).toBe(400);
  }
  for (const value of ['x'.repeat(257), 'a,b', '\ud800']) {
    expect((await put({ type: 'tag', value })).status).toBe(400);
  }
  for (const value of [
    'missing-slash',
    '//external',
    '/\\external',
    '/[slug]',
    '/a/../b',
    '/a?q=x',
    '/a#x',
    '/' + 'y'.repeat(1024),
  ]) {
    expect((await put({ type: 'path', value })).status).toBe(400);
    expect((await POST(request('?type=path&value=' + encodeURIComponent(value)))).status).toBe(400);
  }
  const long = 'content-post-' + 'x'.repeat(255);
  for (const value of [
    [],
    'string',
    {},
    ['first', {}],
    ['one', ' '],
    ['content', long],
    ['content-post', long],
    Array(129).fill('x'),
  ]) {
    expect((await put({ type: 'tags', value })).status).toBe(400);
  }
  expect((await POST(request('?type=tag&value=%20'))).status).toBe(400);
  expect((await put({ type: 'all', value: 'x' })).status).toBe(400);
  expect(calls).toEqual([]);
  expect(logs).toEqual([]);
});

test('POST and PUT use immediate invalidation and cover long legacy slugs with both parents', async () => {
  const long = 'content-post-' + 'x'.repeat(255);
  const values = [long, 'content-post', 'content'];
  const batch = await put({ type: 'tags', value: values, secret: key }, '');
  expect(batch.status).toBe(200);
  expect(await batch.json()).toMatchObject({ revalidated: true, type: 'tags', value: values });
  expect((await put({ type: 'path', value: '/ru/news' }, '', '?secret=' + key)).status).toBe(200);
  expect((await POST(request('?type=tag&value=content%3A42'))).status).toBe(200);
  expect((await POST(request('?type=all&secret=' + key, ''))).status).toBe(200);
  expect(calls).toEqual([
    ['tag', 'content-post', { expire: 0 }],
    ['tag', 'content', { expire: 0 }],
    ['path', '/ru/news'],
    ['tag', 'content:42', { expire: 0 }],
    ['path', '/', 'layout'],
  ]);
  expect(logs).toEqual([]);
});

test('real internal failures keep status 500 without echoing a secret or a URL', async () => {
  const fail = async () => {
    throw new Error('unexpected ?secret=' + key);
  };
  const broken = request('', key, '{}');
  broken.json = fail;
  const duringRead = await PUT(broken);
  mock.method(cache, 'revalidatePath', () => {
    throw new Error('aborted ?secret=' + key);
  });
  const onPost = await POST(request('?type=all'));
  const onPut = await put({ type: 'path', value: '/news' });
  for (const result of [duringRead, onPost, onPut]) {
    expect(result.status).toBe(500);
    expect(await result.json()).toEqual({ error: 'Internal server error' });
  }
  expect(logs).toEqual(Array(3).fill(['Cache revalidation failed']));
});

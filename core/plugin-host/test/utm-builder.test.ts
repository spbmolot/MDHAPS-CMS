import { createRequire } from 'node:module';

import { expect, it } from 'vitest';

const plugin = createRequire(import.meta.url)('../../../examples/plugins/utm-builder/index.js');
const build = (body: unknown) => plugin.routes[0].handler({ body }).body;

it('replaces only supplied tags, preserving query bytes, duplicates and fragment', () => {
  const url = 'https://example.org/a?q=a%20b&%75tm_source=1&q=c&utm_source=2&utm_term=x#part?y';
  const result = build({ url, utm_source: ' A&B ', utm_term: ' ', utm_content: 'я +' });
  expect(result.url).toBe(
    'https://example.org/a?q=a%20b&q=c&utm_term=x&utm_source=A%26B&utm_content=%D1%8F+%2B#part?y'
  );
  expect(build({ url: result.url, utm_source: 'A&B', utm_content: 'я +' })).toEqual(result);
});

it('does not reserialize query values or a Unicode fragment', () => {
  const url = "https://example.org?q=O'Reilly?x#раздел#2";
  expect(build({ url, utm_source: 'mail' }).url).toBe(
    "https://example.org?q=O'Reilly?x&utm_source=mail#раздел#2"
  );
});

it('adds a query before a fragment', () => {
  expect(
    build({ url: 'http://example.org/#a', utm_medium: 'email', utm_campaign: 'launch' }).url
  ).toBe('http://example.org/?utm_medium=email&utm_campaign=launch#a');
});

it.each([
  'invalid',
  '//example.org',
  'javascript:foo',
  'https://user:pass@example.org',
  'http://[x]',
  'https:///missing',
])('rejects %s', (url) => {
  expect(build({ url, utm_source: 'a' }).error.code).toBe('bad_request');
});

it.each([' ', null, {}, 'a'.repeat(513)])('rejects empty or invalid tags', (utm_source) => {
  expect(build({ url: 'https://example.org', utm_source }).error.code).toBe('bad_request');
});

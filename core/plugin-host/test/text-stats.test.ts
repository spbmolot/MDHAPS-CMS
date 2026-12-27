import { createRequire } from 'node:module';

import { expect, it } from 'vitest';

const plugin = createRequire(import.meta.url)('../../../examples/plugins/text-stats/index.js');
const count = (body: unknown) => plugin.routes[0].handler({ body }).body;

it('counts words or characters per field', () => {
  const fields = { title: 'Привет, мир', body: " It's a well-known fact " };
  expect(count({ fields, unit: 'words' }).rows).toEqual([
    { path: 'title', count: 2 },
    { path: 'body', count: 4 },
  ]);
  expect(count({ fields, unit: 'characters' }).rows[0]).toEqual({ path: 'title', count: 11 });
  expect(count({ fields, unit: 'words', skip_short: true }).rows).toEqual([
    { path: 'body', count: 4 },
  ]);
});

it.each([{}, { fields: [], unit: 'words' }, { fields: { a: 1 }, unit: 'words' }, { fields: {} }])(
  'rejects %j',
  (body) => {
    expect(count(body).error.code).toBe('bad_request');
  }
);

import { createRequire } from 'node:module';

import { expect, it } from 'vitest';

const plugin = createRequire(import.meta.url)(
  '../../../examples/plugins/brand-dictionary/index.js'
);
const check = (rules: string, fields: Record<string, unknown>) =>
  plugin.routes[0].handler({ body: { fields } }, { settings: { rules } }).body;

it('matches literal phrases and Unicode words, ignoring canonical spelling and substrings', () => {
  expect(
    check('молот => Молот\r\n\nA.B => AB\nOld name => New name', {
      title: 'Молот молоток «МОЛОТ» МОЛОТ',
      'blocks.0.body': 'AxB A.B old name',
    })
  ).toEqual({
    suggestions: [
      { path: 'title', found: 'МОЛОТ', preferred: 'Молот', count: 2 },
      { path: 'blocks.0.body', found: 'A.B', preferred: 'AB', count: 1 },
      { path: 'blocks.0.body', found: 'old name', preferred: 'New name', count: 1 },
    ],
    truncated: false,
  });
});

it.each(['', 'bad', 'a =>', 'a => a', 'a => b\nA => c', 'a => b => c'])(
  'reports invalid settings instead of a clean result: %s',
  (rules) => {
    expect(check(rules, { title: 'a' }).error.code).toBe('settings');
  }
);

it('uses the same Unicode case folding for duplicate rules and matching', () => {
  expect(check('İstanbul => Istanbul', { title: 'İstanbul' }).suggestions).toEqual([
    { path: 'title', found: 'İstanbul', preferred: 'Istanbul', count: 1 },
  ]);
  expect(check('Σ => Sigma\nς => Other', { title: 'σ' }).error.code).toBe('settings');
});

it('accepts 100 rules but rejects the 101st unique term', () => {
  const rules = Array.from({ length: 100 }, (_, i) => 'term' + i + ' => brand').join('\n');
  const fields = { title: 'term99' };
  expect(check(rules, fields).suggestions).toHaveLength(1);
  expect(check(rules + '\nextra => brand', fields).error.code).toBe('settings');
});

it('rejects oversized and non-text inputs and caps the number of groups', () => {
  for (const title of ['a'.repeat(100001), 1, null, []]) {
    expect(check('a => b', { title }).error.code).toBe('bad_request');
  }
  const fields = Object.fromEntries(Array.from({ length: 101 }, (_, i) => [i, 'a']));
  const report = check('a => b', fields);
  expect(report.truncated).toBe(true);
  expect(report.suggestions).toHaveLength(100);
});

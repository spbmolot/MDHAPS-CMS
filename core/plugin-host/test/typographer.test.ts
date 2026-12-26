import path from 'node:path';

import { expect, it, vi } from 'vitest';

import { loadPlugins } from '../src/loader';
import { PluginRunner } from '../src/runner';

it('previews only prose and rejects empty or oversized fields', async () => {
  const loaded = await loadPlugins(path.resolve(__dirname, '../../../examples/plugins'));
  const runner = new PluginRunner(loaded, {
    timeoutMs: 4000,
    apiOrigin: 'http://localhost',
    log: vi.fn(),
  });
  const preview = (text: unknown) =>
    runner.runRoute(
      { slug: 'typographer', settings: {} },
      { method: 'POST', path: '/preview', body: { text }, headers: {}, query: {} },
      {}
    );
  const protectedText = [
    '<a title="a - b" href="/a-b"><b>"link" - x</b></a>',
    '<PRE><code>"a" - b</code></PRE> &amp; <!-- "x" - y -->',
    '["label" - test](https://example.org/a-(b) "a - b")',
    '`"code" - x` https://example.org/a--b',
    '```js\nconst x = "a - b";\n```',
    '~~~\n"block" -- b\n~~~',
    '    "indent" - code',
    '    <strong>"a" - b</strong>',
    '    <p>"x" - y</p>',
    '<div>\n    <pre>\n"x" - y\n    </pre>\n</div>',
    '  - nested item',
    '> - quoted item',
    '- - -',
  ].join('\r\n');
  const expected =
    '<p title="a - b">«Привет» — мир — 2025-01</p>\n' + protectedText + '\n«Ещё» — раз';
  const input =
    '<p title="a - b">"Привет" - мир -- 2025-01</p>\n' + protectedText + '\n"Ещё" - раз';
  for (const source of [input, expected]) {
    const result = await preview(source);
    expect(result.status).toBe(200);
    expect(JSON.parse(result.body)).toEqual({ text: expected });
  }
  const formatted = '<code>`</code> "A <b>B</b> &amp; C" - D <code>`</code>';
  const indented = '<p>\n    <strong>"a" - b</strong>\n</p>';
  expect(JSON.parse((await preview(indented)).body).text).toBe(
    '<p>\n    <strong>«a» — b</strong>\n</p>'
  );
  expect(JSON.parse((await preview(formatted)).body).text).toBe(
    '<code>`</code> «A <b>B</b> &amp; C» — D <code>`</code>'
  );
  for (const value of [null, ' ', 'x'.repeat(100001)])
    expect((await preview(value)).status).toBe(400);
}, 20000);

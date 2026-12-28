import path from 'node:path';

import { expect, it, vi } from 'vitest';

import { loadPlugins } from '../src/loader';
import { PluginRunner } from '../src/runner';

// Each of the eight requests starts a Python process. The route limit still applies to each one.
it('exports editor HTML, including nested lists, and rejects empty or invalid articles', async () => {
  const loaded = await loadPlugins(path.resolve(__dirname, '../../../examples/plugins'));
  const runner = new PluginRunner(loaded, {
    timeoutMs: 4000,
    apiOrigin: 'http://localhost',
    log: vi.fn(),
  });
  const download = (body: unknown) =>
    runner.runRoute(
      { slug: 'markdown-export', settings: {} },
      { method: 'POST', path: '/export', body: { title: 'Статья', body }, headers: {}, query: {} },
      {}
    );
  const response = await download(
    '<h2>One &amp; two</h2><ol start="10"><li><p>First</p><ul><li><p>Nested</p></li></ul></li>' +
      '<li><p><a href="/a (b)?x=1&amp;y=2">Second</a></p></li></ol>' +
      '<p><a href="javascript:alert(1)">Text</a> <strong>only</strong></p><script>hidden</script>'
  );
  expect(response.status).toBe(200);
  expect(JSON.parse(response.body).markdown).toBe(
    '# Статья\n\n## One & two\n\n10. First\n    - Nested\n11. [Second](/a%20%28b%29?x=1&y=2)\n\nText **only**\n'
  );
  expect(
    JSON.parse((await download('<img src="/img"><h2>Next</h2><p>A<img src="/icon">B</p>')).body)
      .markdown
  ).toBe('# Статья\n\n![](/img)\n\n## Next\n\nA![](/icon)B\n');
  expect(
    JSON.parse((await download('<ul><li><p>A</p><ol start="3"><li>B</li></ol></li></ul>')).body)
      .markdown
  ).toBe('# Статья\n\n- A\n\n  3. B\n');
  expect(
    JSON.parse((await download('<p>1.</p><p>---</p><p>+</p><p>- text</p>')).body).markdown
  ).toBe('# Статья\n\n1\\.\n\n\\---\n\n\\+\n\n\\- text\n');
  for (const value of [null, '<p></p>', 'x'.repeat(500001), '<div>'.repeat(70)]) {
    expect((await download(value)).status).toBe(400);
  }
}, 20000);

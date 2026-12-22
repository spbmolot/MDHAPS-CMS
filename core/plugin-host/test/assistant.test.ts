import { createRequire } from 'node:module';
import path from 'node:path';

import { afterEach, expect, it, vi } from 'vitest';

// Load the shipped plugin itself, including its OpenAI-compatible client.
type Settings = Record<string, unknown>;
type Context = {
  settings: Settings;
  log: { warn: ReturnType<typeof vi.fn>; info: ReturnType<typeof vi.fn> };
};
type Route = {
  path: string;
  handler: (req: { body: Settings }, ctx: Context) => Promise<{ body: unknown }>;
};
const plugin: { routes: Route[] } = createRequire(path.join(__dirname, 'assistant.test.ts'))(
  '../../../examples/plugins/ai-assistant/index.js'
);
const log = { warn: vi.fn(), info: vi.fn() };
const settings = { model: 'local', apiKey: 'test-key', baseUrl: 'http://localhost:11434/v1' };
const call = async (route: string, body: Settings) => {
  const action = plugin.routes.find((item) => item.path === route);
  if (!action) throw new Error('Missing route');
  return (await action.handler({ body }, { settings, log })).body;
};
const reply = (content: string) =>
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue(Response.json({ choices: [{ message: { content } }] }))
  );
afterEach(() => {
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

it('only proposes changes with the same links, tags and placeholders', async () => {
  const text = '<p>Hello {name}, please see <a href="/news">our reports</a>.</p>';
  const rewrite = text.replace('Hello', 'Welcome');
  reply(JSON.stringify({ text: rewrite }));
  expect(await call('/rewrite', { text, tone: 'friendly' })).toEqual({ text: rewrite });
  for (const bad of [
    text.replace('/news', '/other'),
    text.replace('{name}', ''),
    text + '<img>',
    '',
  ]) {
    reply(JSON.stringify({ text: bad }));
    expect(await call('/rewrite', { text })).toMatchObject({ error: { code: 'bad_response' } });
  }
});

it('validates requests before making an inference call', async () => {
  const fetch = vi.fn();
  vi.stubGlobal('fetch', fetch);
  for (const body of [
    { text: ' ' },
    { text: 'x'.repeat(30001) },
    { text: 'Hi', tone: 'unexpected' },
  ]) {
    expect(await call('/rewrite', body)).toMatchObject({ error: { code: 'bad_request' } });
  }
  expect(fetch).not.toHaveBeenCalled();
});

it('does not disclose provider diagnostics, prompts or credentials', async () => {
  for (const response of [
    new Response('provider reflected test-key private-data', { status: 503 }),
    new Response('private-data'),
    Response.json({ choices: [{ message: { content: '{private-data}' } }] }),
  ]) {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response));
    const failure = await call('/translate', {
      fields: { title: 'private-data' },
      targetLocale: 'ru',
    });
    expect(failure).toHaveProperty('error.code');
    expect(JSON.stringify([failure, log.warn.mock.calls, log.info.mock.calls])).not.toMatch(
      /private-data|test-key/
    );
  }
});

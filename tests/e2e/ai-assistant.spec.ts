import { once } from 'node:events';
import { createServer } from 'node:http';
import type { AddressInfo } from 'node:net';

import { expect, test } from '@playwright/test';

import schema from '../../examples/page-builder/content-types.json';

import { ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_URL, API_URL, SITE_URL } from './env';
import { login } from './helpers';

// Exercise the real plugin host and HTTP client. No model, credential or external
// service is needed. Only the provider at the far end is simulated.
test('AI suggestions need human review, preserve links and leave drafts intact on failure', async ({
  page,
  request,
}) => {
  test.setTimeout(180_000);
  const session = await request.post(API_URL + '/api/auth/login', {
    data: { email: ADMIN_EMAIL, password: ADMIN_PASSWORD },
  });
  expect(session.ok()).toBeTruthy();
  const headers = { Authorization: 'Bearer ' + (await session.json()).access_token };
  const registry = API_URL + '/api/plugins';
  const plugin = registry + '/ai-assistant';
  const settings = plugin + '/settings';
  const endpoint = API_URL + '/api/content-types/page';
  const slug = 'studio-' + Date.now();
  const content = API_URL + '/api/content/page/' + slug;
  const translations = API_URL + '/api/i18n/content/page/' + slug + '/translations';
  const source = 'Visit the studio this weekend';
  const updated = 'Come by this weekend!';
  const seo = {
    meta_title: 'Weekend in the studio',
    meta_description: 'Meet the printmakers.',
    og_title: 'Print with us',
    og_description: 'A weekend of ink and paper.',
  };
  const model = 'e2e-chat';
  const key = 'test-only-ai-key';
  expect((await request.post(registry + '/sync', { headers })).ok()).toBeTruthy();
  const previous = (await (await request.get(settings, { headers })).json()).settings;
  // Do not replace the settings of an already configured provider.
  expect(previous.model && previous.model !== model).toBeFalsy();
  expect(previous.apiKey && previous.model !== model).toBeFalsy();
  const original = await (await request.get(endpoint, { headers })).json();
  const fields = original.fields.filter((field: { source?: string }) => !field.source);
  expect(fields.some((field: { name: string }) => field.name === 'blocks')).toBe(false);
  const locale = await request.post(API_URL + '/api/i18n/locales', {
    headers,
    data: { code: 'ru', name: 'Russian', native_name: 'Русский' },
  });
  expect([201, 409]).toContain(locale.status());

  let offline = false;
  let seoInput = '';
  let rewriteInput = '';
  let imageSent = false;
  const server = createServer(async (req, res) => {
    if (
      req.url !== '/v1/chat/completions' ||
      req.method !== 'POST' ||
      req.headers.authorization !== 'Bearer ' + key
    ) {
      res.writeHead(400).end();
      return;
    }
    if (offline) {
      res.writeHead(503).end('provider unavailable');
      return;
    }
    const chunks: Buffer[] = [];
    for await (const chunk of req) chunks.push(chunk);
    const { messages, model: requestedModel } = JSON.parse(Buffer.concat(chunks).toString());
    const system = String(messages[0].content);
    const prompt = String(messages.at(-1).content);
    let answer = '';
    if (requestedModel === 'e2e-vision') {
      imageSent = messages[0].content[1]?.image_url?.url?.startsWith('data:image/png;base64,');
      answer = 'A sample of red ink.';
    } else if (/rewrite/i.test(system)) {
      rewriteInput = prompt;
      answer = JSON.stringify({ text: updated });
    } else if (/translator/i.test(system)) {
      answer = JSON.stringify({
        title: 'Мастерская',
        'blocks.0.title': 'Загляните в выходные!',
        'blocks.0.button.url': '/wrong',
      });
    } else if (/seo/i.test(system)) {
      seoInput = prompt;
      answer = JSON.stringify(seo);
    }
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ choices: [{ message: { content: answer } }] }));
  });
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  const baseUrl = 'http://127.0.0.1:' + (server.address() as AddressInfo).port + '/v1';
  try {
    const config = await request.put(settings, {
      headers,
      data: {
        provider: 'openai-compatible',
        model,
        visionModel: 'e2e-vision',
        baseUrl,
        apiKey: key,
        allowPrivateNetworks: true,
      },
    });
    expect(config.ok()).toBeTruthy();
    expect((await config.json()).settings.apiKey).toBe('********');
    expect((await request.post(plugin + '/enable', { headers })).ok()).toBeTruthy();
    const blocks = schema.page.fields.find((item) => item.name === 'blocks');
    expect(
      (await request.put(endpoint, { headers, data: { fields: [...fields, blocks] } })).ok()
    ).toBeTruthy();
    const entry = await request.post(API_URL + '/api/content/page', {
      headers,
      data: {
        slug,
        status: 'draft',
        fields: {
          title: 'Studio',
          body: '<p>Print workshop</p>',
          blocks: [{ type: 'hero', title: source, button: { label: 'Journal', url: '/blog' } }],
        },
      },
    });
    expect(entry.ok()).toBeTruthy();

    await login(page);
    const editor = ADMIN_URL + '/content/edit?type=page&slug=' + slug;
    await page.goto(editor);
    const field = page.locator('[id="field-blocks.0.title"]');
    await expect(field).toHaveValue(source);
    await page.locator('#ai-assistant-rewrite-field').selectOption('blocks.0.title');
    await page.locator('#ai-assistant-rewrite-tone').selectOption('friendly');
    await page.getByTestId('ai-assistant-rewrite-request').click();
    await expect(page.locator('#ai-assistant-rewrite-preview')).toHaveValue(updated);
    expect(rewriteInput).toContain(source);
    await expect(field).toHaveValue(source);
    await field.fill('More recent manual edit');
    await expect(page.getByTestId('ai-assistant-rewrite-stale')).toBeVisible();
    await expect(page.getByTestId('ai-assistant-rewrite-apply')).toBeDisabled();
    await page.getByTestId('ai-assistant-rewrite-request').click();
    await page.getByTestId('ai-assistant-rewrite-apply').click();
    await expect(field).toHaveValue(updated);
    await expect(page.locator('[id="field-blocks.0.button.url"]')).toHaveValue('/blog');
    await page.getByRole('button', { name: 'Generate SEO' }).click();
    await expect(page.locator('#meta-title')).toHaveValue(seo.meta_title);
    await expect(page.locator('#meta-og-title')).toHaveValue(seo.og_title);
    await expect(page.locator('#meta-og-description')).toHaveValue(seo.og_description);
    expect(seoInput).toContain(updated);
    expect(seoInput).not.toContain('/blog');
    expect((await (await request.get(content, { headers })).json()).fields.blocks[0].title).toBe(
      source
    );
    await page.locator('#status').selectOption('published');
    await page.getByRole('button', { name: 'Save Changes' }).click();
    await expect(page).toHaveURL(/\/content\?type=page$/);
    await page.goto(SITE_URL + '/' + slug);
    await expect(page).toHaveTitle(seo.meta_title);
    await expect(page.locator('meta[name="description"]')).toHaveAttribute(
      'content',
      seo.meta_description
    );
    await expect(page.locator('meta[property="og:title"]')).toHaveAttribute(
      'content',
      seo.og_title
    );
    await expect(page.locator('meta[property="og:description"]')).toHaveAttribute(
      'content',
      seo.og_description
    );

    await page.goto(editor);
    await page.getByRole('button', { name: /Translations/ }).click();
    await page.getByRole('button', { name: /Русский/ }).click();
    const translation = page.getByTestId('translation-editor');
    const status = translation.getByTestId('translation-status');
    await status.selectOption('published');
    await translation.getByRole('button', { name: 'AI translate' }).click();
    await expect(translation.locator('[id="translation-blocks.0.title"]')).toHaveValue(
      'Загляните в выходные!'
    );
    await expect(translation.locator('[id="translation-blocks.0.button.url"]')).toHaveValue(
      '/blog'
    );
    await expect(status).toHaveValue('draft');
    expect((await (await request.get(translations, { headers })).json()).total).toBe(0);
    await translation.getByRole('button', { name: 'Save translation' }).click();
    await expect(translation).toBeHidden();
    const stored = await (await request.get(translations, { headers })).json();
    expect(stored.items[0].status).toBe('draft');
    expect((await request.get(translations + '/ru')).status()).toBe(404);

    await page.goto(ADMIN_URL + '/media');
    const filename = slug + '.png';
    const upload = page.waitForResponse(
      (r) => r.url() === API_URL + '/api/media/upload' && r.request().method() === 'POST'
    );
    await page.locator('input[type=file]').setInputFiles({
      name: filename,
      mimeType: 'image/png',
      buffer: Buffer.from(
        'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==',
        'base64'
      ),
    });
    const media = await (await upload).json();
    await page.getByRole('button', { name: media.filename, exact: true }).click();
    await page.getByRole('button', { name: 'Generate alt text' }).click();
    await expect(page.locator('#media-alt-text')).toHaveValue('A sample of red ink.');
    expect(imageSent).toBe(true);

    await page.goto(editor);
    await field.fill('Last manual change');
    offline = true;
    await page.getByTestId('ai-assistant-rewrite-request').click();
    await expect(page.getByRole('alert').filter({ hasText: /503/ })).toBeVisible();
    await expect(field).toHaveValue('Last manual change');
    await expect(page.getByRole('button', { name: 'Save Changes' })).toBeEnabled();
  } finally {
    server.close();
    server.closeAllConnections();
    await request.post(plugin + '/disable', { headers });
    await request.put(settings, {
      headers,
      data: { provider: 'ollama', model, apiKey: '', allowPrivateNetworks: false },
    });
    await request.delete(content, { headers });
    expect((await request.put(endpoint, { headers, data: { fields } })).ok()).toBeTruthy();
  }
});

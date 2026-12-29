import { readFile } from 'node:fs/promises';

import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL, SITE_URL } from './env';
import { apiHeaders, login } from './helpers';

test('build a conditional form and process a private attachment in the inbox', async ({
  page,
  request,
  browser,
}) => {
  test.setTimeout(150_000);
  const slug = 'contact-' + Date.now();
  const headers = await apiHeaders(request);
  const reader = await browser.newPage({ viewport: { width: 390, height: 850 } });
  const pick = (key: string) => page.getByTestId('forms-' + key);
  const field = (key: string) => reader.getByTestId('public-field-' + key);
  const card = pick('card-' + slug);
  const logo = Buffer.from(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=',
    'base64'
  );
  await login(page);
  await page.goto(ADMIN_URL + '/forms');
  await pick('create').click();
  await pick('template-contact').click();
  await pick('language').selectOption('en');
  await pick('slug').fill(slug);
  await pick('title').fill('Tell us about your project');
  await pick('add-checkbox').click();
  await pick('field-label').fill('Attach a plan');
  await pick('add-file').click();
  await pick('field-required').check();
  await pick('condition').selectOption('checkbox');
  await pick('published').check();
  await pick('save').click();
  await expect(card).toBeVisible();
  const url = await card.getByTestId('forms-open').getAttribute('href');
  expect(url).toContain('/forms/' + slug);
  await reader.goto(SITE_URL + '/en/forms/' + slug);
  await expect(reader.getByTestId('public-form')).toBeVisible();
  await expect(
    reader.getByText('Tell us about your project', { exact: true }).first()
  ).toBeVisible();
  await expect(field('file')).toHaveCount(0);
  await field('name').fill('Lea West');
  await field('email').fill('lea@example.org');
  await field('message').fill('Can you review this plan?');
  await field('checkbox').check();
  await field('file').setInputFiles({ name: 'plan.png', mimeType: 'image/png', buffer: logo });
  await reader.getByTestId('public-submit').click();
  await expect(reader.getByTestId('public-error')).toBeVisible();
  await reader.getByTestId('public-consent').check();
  await reader.getByTestId('public-submit').click();
  await expect(reader.getByTestId('public-success')).toBeVisible();
  expect(await reader.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
    390
  );
  await reader.close();
  await page.reload();
  await card.getByTestId('forms-inbox').click();
  const lead = page.getByTestId('lead-detail');
  await expect(lead).toContainText('Lea West');
  await expect(lead).toContainText('lea@example.org');
  const id = await lead.getAttribute('data-lead');
  const api = API_URL + '/api/leads/' + id;
  const response = await request.get(api, { headers });
  expect(response.ok()).toBeTruthy();
  const record = await response.json();
  expect(record.locale).toBe('en');
  expect(record.files).toHaveLength(1);
  expect((await request.get(api + '/files/' + record.files[0].id)).status()).toBe(401);
  const downloaded = page.waitForEvent('download');
  await page.getByTestId('lead-file-file').click();
  const file = await downloaded;
  expect(file.suggestedFilename()).toBe('plan.png');
  expect(await readFile(await file.path())).toEqual(logo);
  await page.getByTestId('lead-status').selectOption('in_progress');
  await page.getByTestId('lead-note').fill('Follow up on Monday');
  await page.getByTestId('lead-save').click();
  await expect(page.getByTestId('lead-save')).toBeDisabled();
  await expect
    .poll(async () => (await (await request.get(api, { headers })).json()).status)
    .toBe('in_progress');
  await page.goto(ADMIN_URL + '/forms?lead=' + id);
  await expect(page.getByTestId('lead-note')).toHaveValue('Follow up on Monday');
  await page.setViewportSize({ width: 390, height: 850 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  const forms = await (await request.get(API_URL + '/api/forms', { headers })).json();
  const form = forms.forms.find((item: { slug: string }) => item.slug === slug);
  expect(form.submissions).toBe(1);
  expect(form.views).toBeGreaterThanOrEqual(1);
  expect(form.counts.in_progress).toBe(1);
  page.once('dialog', (dialog) => dialog.accept());
  await page.getByTestId('lead-delete').click();
  await expect.poll(async () => (await request.get(api, { headers })).status()).toBe(404);
  // Other forms may still have leads. The inbox can open the next one automatically.
  await expect(page.getByTestId('lead-row-' + id)).toHaveCount(0);
  await expect(page.locator(`[data-lead="${id}"]`)).toHaveCount(0);
  await page.goto(ADMIN_URL + '/forms');
  await card.getByTestId('forms-edit').click();
  await pick('published').uncheck();
  await pick('save').click();
  await expect(card).toBeVisible();
  expect((await request.get(SITE_URL + '/en/forms/' + slug)).status()).toBe(404);
});

test('preview clears hidden choices and checks the same catalog as publication', async ({
  page,
}) => {
  await login(page);
  await page.goto(ADMIN_URL + '/forms');
  const pick = (key: string) => page.getByTestId('forms-' + key);
  await pick('create').click();
  await pick('template-blank').click();
  await pick('add-checkbox').click();
  await pick('add-select').click();
  await pick('condition').selectOption('checkbox');
  await pick('add-email').click();
  await pick('condition').selectOption('select');
  await pick('preview').click();
  const canvas = pick('canvas');
  const parent = canvas.locator('input[type=checkbox]').first();
  await expect(canvas.locator('input[type=checkbox]')).toHaveCount(2);
  await parent.check();
  await pick('preview-select').selectOption('option_1');
  await expect(canvas.locator('input[type=email]')).toBeVisible();
  await parent.uncheck();
  await parent.check();
  await expect(pick('preview-select')).toHaveValue('');
  await expect(canvas.locator('input[type=email]')).toHaveCount(0);
  await pick('add-specialist').click();
  await pick('field-required').check();
  const catalog = page.waitForResponse(
    (r) => r.request().method() === 'GET' && r.url().startsWith(API_URL + '/api/forms/options?')
  );
  await pick('preview').click();
  const response = await catalog;
  expect(response.ok()).toBeTruthy();
  const options = await response.json();
  await expect(pick('preview-specialist').locator('option')).toHaveCount(
    options.specialist.length + 1
  );
  await expect(canvas.locator('input[type=checkbox]')).toHaveCount(2);
});

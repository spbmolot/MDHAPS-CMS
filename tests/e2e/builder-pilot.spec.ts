import { readFile } from 'node:fs/promises';

import { expect, test } from '@playwright/test';

import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, login } from './helpers';

test('an opt-in page trial counts surviving library copies and exports only measurements', async ({
  page,
  request,
}) => {
  test.setTimeout(100_000);
  const headers = await apiHeaders(request);
  const schema = API_URL + '/api/content-types/page';
  const original = (await (await request.get(schema, { headers })).json()).fields.filter(
    (field: { source?: string }) => !field.source
  );
  const fields = [
    ...original,
    {
      name: 'blocks',
      type: 'blocks',
      label: 'Blocks',
      block_types: [
        {
          name: 'hero',
          label: 'Hero',
          children: [{ name: 'title', type: 'text', label: 'Title', required: true }],
        },
      ],
    },
  ];
  const slug = 'builder-study-' + Date.now();
  const content = API_URL + '/api/content/page';
  const sections = API_URL + '/api/sections';
  const form = page.getByTestId('builder-pilot');
  const start = form.getByRole('button', { name: 'Start timing' });
  const create = page.getByRole('button', { name: 'Create', exact: true });
  const results = page.getByTestId('builder-results');
  expect((await request.put(schema, { headers, data: { fields } })).ok()).toBeTruthy();
  let sectionId: string | undefined;
  try {
    const created = await request.post(sections, {
      headers,
      data: {
        name: slug,
        block: { type: 'hero', title: 'Private section' },
      },
    });
    expect(created.ok()).toBeTruthy();
    sectionId = (await created.json()).id;

    await login(page);
    await page.goto(ADMIN_URL + '/content/new?type=page');
    await expect(page.getByRole('timer')).toHaveCount(0);
    await form.locator('summary').click();
    await form.getByLabel('Editorial team').selectOption('');
    await form.getByLabel('Anonymous code').fill('desk@example.org');
    await expect(start).toBeDisabled();
    await form.getByLabel('Anonymous code').fill('desk-3');
    await form.getByLabel('Session type').selectOption('control');
    await start.click();
    await expect(page.getByRole('timer')).toContainText('desk-3');
    await page.locator('#field-title').fill('Keep this draft');
    await page.getByRole('button', { name: 'Cancel timing' }).click();
    await expect(page.locator('#field-title')).toHaveValue('Keep this draft');
    await form.locator('summary').click();
    await expect(form).toContainText('Open a blank page');
    await page.reload();
    await form.locator('summary').click();
    await form.getByLabel('Editorial team').selectOption('studio');
    await start.click();
    await page.locator('#field-title').fill('Private page');
    await page.locator('#slug').fill(slug);
    await page.locator('[data-field-path="body"] .ProseMirror').fill('Private body');
    const library = page.getByTestId('sections');
    await library.locator('summary').click();
    await library.locator('select').first().selectOption(String(sectionId));
    const insert = library.getByRole('button', { name: 'Insert a copy' });
    await insert.click();
    await insert.click();
    await page.getByTestId('remove-blocks.1').click();
    await page.getByTestId('duplicate-blocks.0').click();
    await page.getByTestId('move-down-blocks.0').click();
    const title = page.locator('[id="field-blocks.1.title"]');
    // Empty values trigger native required validation before the React submit handler.
    await title.fill(' ');
    await create.click();
    await expect(title).toHaveAttribute('aria-invalid', 'true');
    await expect(page.getByRole('timer')).toBeVisible();
    await title.fill('Private revision');
    await page.getByTestId('remove-blocks.1').click();
    await page
      .locator('[data-field-path="blocks"]')
      .getByRole('button', { name: 'Undo', exact: true })
      .click();
    await expect(title).toHaveValue('Private revision');
    const saved = page.waitForRequest((r) => r.url() === content && r.method() === 'POST');
    await create.click();
    await expect(results).toBeVisible();
    const blocks = (await saved).postDataJSON().fields.blocks;
    expect(blocks).toEqual([
      {
        type: 'hero',
        title: 'Private section',
        _block_id: expect.stringMatching(/^[0-9a-f]{32}$/),
      },
      {
        type: 'hero',
        title: 'Private revision',
        _block_id: expect.stringMatching(/^[0-9a-f]{32}$/),
      },
    ]);
    expect(blocks[0]._block_id).not.toBe(blocks[1]._block_id);
    await results.getByLabel('Preview vs. publication').selectOption('mismatch');
    await results.getByLabel('Successful imports').fill('2');
    await results.getByLabel('Rejected or failed imports').fill('1');
    await results.locator('summary').click();
    await results.getByLabel('Arranging blocks').check();
    await results.getByLabel('Repetitions').fill('3');
    await results.getByLabel('Total seconds').fill('45');
    const download = async () => {
      const file = page.waitForEvent('download');
      await results.getByRole('button', { name: 'Download JSON' }).click();
      return JSON.parse(await readFile(await (await file).path(), 'utf8'));
    };
    const report = await download();
    expect(report).toEqual({
      schema: 'mdhaps.builder.v1',
      session_id: expect.stringMatching(/^[a-f0-9-]{36}$/),
      source: 'synthetic',
      site: 'studio',
      elapsed_ms: expect.any(Number),
      blocks: 2,
      reused_sections: 1,
      preview_checks: 1,
      preview_mismatches: 1,
      import_attempts: 3,
      import_failures: 1,
      costs: [{ category: 'block', code: 'layout', count: 3, total_ms: 45000 }],
    });
    expect(report.elapsed_ms).toBeGreaterThan(0);
    expect(await download()).toEqual(report);
  } finally {
    if (sectionId) await request.delete(sections + '/' + sectionId, { headers });
    await request.delete(content + '/' + slug, { headers });
    expect((await request.put(schema, { headers, data: { fields: original } })).ok()).toBeTruthy();
  }
});

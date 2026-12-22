import { readFileSync } from 'node:fs';

import { expect, test } from '@playwright/test';

import { trialTemplate } from './pilot-template';

const metadata = {
  source: 'control',
  model: 'opus-mt-en-ru',
  trial: '1'.repeat(64),
  pair_id: 'e'.repeat(32),
  site: 'journal',
  schema: 2,
  rubric: 'en-ru-release-v1',
  task_count: 4,
};
const tasks = [1, 2, 3, 4].map((id) => ({
  id,
  source: `Source ${id}`,
  draft: `Черновой вариант ${id}`,
  model_ms: 12.5,
}));

test.beforeEach(async ({ page }) => {
  await page.setContent(
    trialTemplate.replace('PILOT_DATA', () => JSON.stringify({ ...metadata, tasks }))
  );
});

test('an offline reviewer can choose and reset an accent on a narrow screen', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 760 });
  const picker = page.getByRole('button', { name: 'Выбрать акцентный цвет' });
  const accent = () =>
    page.evaluate(() => document.documentElement.style.getPropertyValue('--brand'));
  expect(await accent()).toBe('#19bdd0');
  await picker.click();
  await page.getByRole('button', { name: 'Акцентный цвет Оранжевый' }).click();
  expect(await accent()).toBe('#ff612f');
  await page.getByRole('button', { name: 'По умолчанию' }).click();
  expect(await accent()).toBe('#19bdd0');
  await page.keyboard.press('Escape');
  await expect(picker).toHaveAttribute('aria-expanded', 'false');
  await expect(page.locator('#group')).toBeEnabled();
});

test('reviewers apply the same checks without seeing modes, downloads omit answers', async ({
  page,
}) => {
  await expect(page.locator('#site')).toHaveText('Контрольные материалы · journal');
  await expect(page.locator('#requirements li')).toHaveCount(3);
  await page.locator('#group').selectOption('B');
  for (const { id, draft } of tasks) {
    await page.locator('#start').click();
    await expect(page.locator('#answer')).toHaveValue(id % 2 === 0 ? draft : '');
    if (id > 2) {
      await page.locator('#skip').click();
      continue;
    }
    await page.locator('#answer').fill(`Ответ ${id} <b>текст</b>`);
    await page.locator('#finish').click();
  }
  await expect(page.locator('#save')).toBeHidden();
  await page.locator('#begin-review').click();
  for (let i = 0; i < 2; i++) {
    const original = await page.locator('#original').innerText();
    expect(original).toMatch(/^Source [12]$/);
    await expect(page.locator('#translation')).toHaveText(
      `Ответ ${original.slice(-1)} <b>текст</b>`
    );
    await expect(page.locator('#review')).not.toContainText(/модели|черновик|группа/i);
    await expect(page.locator('#mode')).toBeEmpty();
    const submit = page.locator('#accept-review');
    await expect(submit).toBeDisabled();
    await expect(page.locator('#check-facts')).toHaveValue('');
    await page.locator('#check-meaning').selectOption('yes');
    await page.locator('#check-facts').selectOption(original === 'Source 2' ? 'no' : 'yes');
    await expect(submit).toBeDisabled();
    await page.locator('#check-style').selectOption('yes');
    await submit.click();
  }
  await expect(page.locator('#translation')).toBeEmpty();
  await expect(page.locator('#summary')).toContainText('Без модели · принято 1 из 1');
  await expect(page.locator('#summary')).toContainText('С черновиком · принято 0 из 1');
  await expect(page.locator('#summary')).toContainText('Пропущено заданий · 2');
  const downloading = page.waitForEvent('download');
  await page.locator('#save').click();
  const download = await downloading;
  expect(download.suggestedFilename()).toBe('journal-eeeeeeee-B.json');
  const report = readFileSync(await download.path(), 'utf8');
  expect(report).not.toMatch(/Ответ|Source|Черновой/);
  const good = { meaning: true, facts: true, style: true };
  expect(JSON.parse(report)).toEqual({
    ...metadata,
    group: 'B',
    results: [
      {
        id: 1,
        mode: 'manual',
        skipped: false,
        model_ms: 0,
        editor_ms: expect.any(Number),
        quality: good,
      },
      {
        id: 2,
        mode: 'model',
        skipped: false,
        model_ms: 12.5,
        editor_ms: expect.any(Number),
        quality: { ...good, facts: false },
      },
      { id: 3, mode: 'manual', skipped: true, model_ms: 0, editor_ms: null, quality: null },
      { id: 4, mode: 'model', skipped: true, model_ms: 12.5, editor_ms: null, quality: null },
    ],
  });
});

test('skipping all tasks leaves nothing to review', async ({ page }) => {
  for (let i = 0; i < tasks.length; i++) {
    await page.locator('#start').click();
    await page.locator('#skip').click();
  }
  await expect(page.locator('#save')).toBeVisible();
  await expect(page.locator('#begin-review')).toBeHidden();
});

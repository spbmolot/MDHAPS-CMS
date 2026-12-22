import { readFileSync } from 'node:fs';

import { expect, test } from '@playwright/test';

import { trialTemplate } from './pilot-template';

test('translation timing alternates conditions and exports only anonymous measurements', async ({
  page,
}) => {
  const data = {
    source: 'control',
    model: 'mt',
    trial: 'example',
    tasks: [
      { id: 1, source: 'Private source', draft: 'Первый перевод', model_ms: 15 },
      { id: 2, source: 'Other source', draft: 'Второй перевод', model_ms: 20 },
    ],
  };
  for (const group of ['A', 'B']) {
    await page.goto('about:blank');
    await page.setContent(trialTemplate.replace('PILOT_DATA', () => JSON.stringify(data)));
    await page.locator('#group').selectOption(group);
    await page.locator('#start').click();
    await expect(page.locator('#answer')).toHaveValue(group === 'A' ? 'Первый перевод' : '');
    if (group === 'B') await expect(page.locator('#finish')).toBeDisabled();
    await page.locator('#answer').fill('Финальный текст');
    await page.locator('#finish').click();
    await page.locator('#start').click();
    await expect(page.locator('#answer')).toHaveValue(group === 'B' ? 'Второй перевод' : '');
    await page.locator('#skip').click();
    const download = page.waitForEvent('download');
    await page.locator('#save').click();
    const file = await (await download).path();
    expect(file).toBeTruthy();
    const report = readFileSync(file, 'utf8');
    expect(report).not.toMatch(/Private|Финальный|перевод/);
    const { results } = JSON.parse(report);
    expect(results[0].mode).toBe(group === 'A' ? 'model' : 'manual');
    expect(results[0].editor_ms).toBeGreaterThan(0);
    expect(results[1].editor_ms).toBeNull();
  }
});

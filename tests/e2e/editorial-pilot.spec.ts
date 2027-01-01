import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

import { expect, test } from '@playwright/test';

test('offline pilot requires five humans, four independent completions and a blocked self-approval', async ({
  page,
  browserName,
}) => {
  const url = pathToFileURL(resolve(__dirname, '../../examples/editorial-pilot/index.html')).href;
  // WebKit's offline mode blocks file: navigation too. Block and record every
  // network request so even a silently ignored dependency fails the test.
  const requests: string[] = [];
  await page.context().route(/^https?:/, (route) => {
    requests.push(route.request().url());
    return route.abort('internetdisconnected');
  });
  if (browserName !== 'webkit') await page.context().setOffline(true);
  await page.goto(url);
  const result = page.locator('#result');
  await expect(result).toContainText('Нужны ещё 5');
  for (let i = 0; i < 5; i++) {
    await page.locator('#person' + i).click();
    await page.locator('#start').click();
    for (let j = 0; j < 6; j++) await page.locator('#step' + j).check();
    if (i === 4) await page.locator('#help').check();
    await page.locator('#notes').fill('Sample ' + i);
    await page.locator('#finish').click();
    if (i < 4) await expect(result).toContainText('Нужны ещё');
  }
  await expect(result).toHaveText('Проверьте самосогласование');
  await page.selectOption('#self', 'allowed');
  await expect(result).toHaveText('Проверка не пройдена');
  await page.selectOption('#self', 'blocked');
  await expect(result).toHaveText('Критерий выполнен');
  const pending = page.waitForEvent('download');
  await page.locator('#save').click();
  const data = await readFile(await (await pending).path());
  await page.reload();
  await page
    .locator('#file')
    .setInputFiles({ name: 'test.json', mimeType: 'application/json', buffer: data });
  await expect(result).toHaveText('Критерий выполнен');
  await expect(page.locator('#notes')).toHaveValue('Sample 0');
  await page
    .locator('#file')
    .setInputFiles({ name: 'bad.json', mimeType: 'application/json', buffer: Buffer.from('{}') });
  await expect(page.locator('#notice')).toContainText('Не удалось');
  await expect(result).toHaveText('Критерий выполнен');
  await page.locator('#finish').click();
  await page.locator('#step2').uncheck();
  await page.locator('#finish').click();
  await expect(result).toHaveText('Критерий не выполнен');
  await page.setViewportSize({ width: 375, height: 765 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
  expect(requests).toEqual([]);
});

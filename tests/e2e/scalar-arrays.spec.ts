import { expect, test } from '@playwright/test';

import { ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_URL, API_URL } from './env';
import { login } from './helpers';

test('configure and reorder lists of text, numbers, booleans, selections and relations', async ({
  page,
  request,
}) => {
  test.setTimeout(100_000);
  const name = 'agenda_' + Date.now();
  const type = API_URL + '/api/content-types/' + name;
  const content = API_URL + '/api/content/' + name + '/calendar';
  const session = await request.post(API_URL + '/api/auth/login', {
    data: { email: ADMIN_EMAIL, password: ADMIN_PASSWORD },
  });
  expect(session.ok()).toBeTruthy();
  const headers = { Authorization: 'Bearer ' + (await session.json()).access_token };
  await login(page);
  await page.goto(ADMIN_URL + '/settings/content-types/new');
  await page.getByPlaceholder('e.g. Blog Post', { exact: true }).fill('Agenda');
  await page.getByPlaceholder('e.g. blog_post', { exact: true }).fill(name);
  const builder = page.locator('#page-blocks');
  const addField = builder.getByRole('button', { name: 'Add Field', exact: true });
  const arrays = [
    ['tags', 'text'],
    ['hours', 'number'],
    ['open', 'boolean'],
    ['rooms', 'select'],
    ['links', 'relation'],
  ];
  for (const [field, kind] of arrays) {
    await addField.click();
    await builder.getByLabel('Field Name', { exact: true }).last().fill(field);
    await builder.getByLabel('Label', { exact: true }).last().fill(field);
    await builder
      .getByRole('combobox', { name: 'Field type', exact: true })
      .last()
      .selectOption('array');
    await builder.getByRole('combobox', { name: 'List item type' }).last().selectOption(kind);
  }
  await builder.getByLabel('Options', { exact: false }).fill('North\nSouth');
  await builder.getByLabel('Related content type', { exact: false }).fill('page');
  try {
    await page.getByRole('button', { name: 'Create', exact: true }).click();
    await expect(page).toHaveURL(/\/settings\/content-types$/);
    const schema = await (await request.get(type, { headers })).json();
    expect(schema.fields[3].item.options).toEqual(['North', 'South']);
    expect(schema.fields[4].item.relation_type).toBe('page');
    await page.goto(ADMIN_URL + '/content/new?type=' + name);
    await page.locator('#slug').fill('calendar');
    const input = (path: string) => page.locator('[id="field-' + path + '"]');
    for (const [key] of arrays) await page.getByTestId('add-item-' + key).click();
    await input('tags.0').fill('binding');
    await page.getByTestId('duplicate-tags.0').click();
    await input('tags.1').fill('print');
    await page.getByTestId('move-up-tags.1').click();
    await expect(input('tags.0')).toHaveValue('print');
    await expect(input('open.0')).not.toBeChecked();
    await input('links.0').fill('about');
    await input('rooms.0').selectOption('South');
    await page.getByTestId('toggle-hours.0').click();
    await page.getByRole('button', { name: 'Create', exact: true }).click();
    await expect(input('hours.0')).toHaveAttribute('aria-invalid', 'true');
    await input('hours.0').fill('0');
    await page.getByRole('button', { name: 'Create', exact: true }).click();
    await expect(page).toHaveURL(ADMIN_URL + '/content?type=' + name);
    const saved = await (await request.get(content, { headers })).json();
    expect(saved.fields).toEqual({
      tags: ['print', 'binding'],
      hours: [0],
      open: [false],
      rooms: ['South'],
      links: ['about'],
    });
    await page.goto(ADMIN_URL + '/content/edit?type=' + name + '&slug=calendar');
    await expect(input('hours.0')).toHaveValue('0');
    await expect(input('tags.1')).toHaveValue('binding');
    await expect(input('rooms.0')).toHaveValue('South');
    await expect(input('links.0')).toHaveValue('about');
  } finally {
    await request.delete(content, { headers });
    await request.delete(type, { headers });
  }
});

import path from 'node:path';

import { expect, test } from '@playwright/test';

import { kitLabels } from '../../core/admin/components/visual/LibraryKitLabels';
import {
  draftPayload,
  siteIds,
  siteKit,
  validKitAddresses,
} from '../../core/admin/components/visual/LibraryKits';
import { libraryLabels } from '../../core/admin/components/visual/LibraryLabels';
import {
  compatible,
  containsTemplate,
  readTemplates,
  sectionIds,
  starterTemplates,
} from '../../core/admin/components/visual/LibraryTemplates';
import type { FieldDefinition } from '../../core/admin/lib/contentTypes';
import standard from '../../examples/page-builder/content-types.json';
import studio from '../../examples/studio/site.json';
import { isBlockDesign, resolveDesign } from '../../packages/visual/design';
import { readServiceCards } from '../../packages/visual/services';
import { readStyles } from '../../packages/visual/global';
import defaultTheme from '../../themes/default/theme.json';
import studioTheme from '../../themes/studio/theme.json';

import { ADMIN_URL, API_URL } from './env';
import { apiHeaders, login } from './helpers';

const themes = [
  {
    theme: 'default',
    fields: standard.page.fields,
    supported: defaultTheme.pageBlocks,
    legacy: ['hero', 'features', 'text', 'cta'],
  },
  {
    theme: 'studio',
    fields: studio.types.page.fields,
    supported: studioTheme.pageBlocks,
    legacy: ['hero', 'service_grid'],
  },
];
const additions = ['stats', 'steps', 'pricing', 'faq', 'quote'];
const services = ['design', 'supervision'];

for (const { theme, fields, supported, legacy } of themes) {
  const field = fields.find((f) => f.name === 'blocks') as FieldDefinition;
  test(theme + ' layouts and sections match the shipped schema in all ten languages', () => {
    expect(Object.keys(libraryLabels)).toHaveLength(10);
    for (const labels of Object.values(libraryLabels)) {
      const { pages, sections } = starterTemplates(field, theme, labels, services);
      const ids = sectionIds(sections);
      expect(new Set(ids).size).toBe(ids.length);
      expect(ids.slice(0, legacy.length)).toEqual(legacy.map((name) => 'section-' + name));
      expect(ids).toContain('section-hero-1');
      expect(pages.map((page) => page.name)).toEqual([
        labels.studio,
        theme === 'studio' ? labels.story : labels.journal,
        labels.catalog.service,
        labels.catalog.study,
      ]);
      expect(pages[0].blocks.map((b) => b.type)).toEqual(
        theme === 'studio' ? legacy : ['hero', 'features', 'cta']
      );
      for (const entry of [...pages, ...sections]) {
        expect(compatible(field, entry.blocks, supported), labels.language + ' ' + entry.name).toBe(
          true
        );
      }
      for (const type of additions) expect(ids).toContain('section-' + type);
      const service = pages[2].blocks;
      const study = pages[3].blocks;
      expect(service[0].title).toBe(labels.catalog.hero[0]);
      expect(service.map((b) => b.type)).toEqual(
        expect.arrayContaining(['steps', 'pricing', 'faq'])
      );
      expect(study.map((b) => b.type)).toEqual(expect.arrayContaining(['stats', 'quote']));
      const design = service.find((b) => b.type === 'pricing')?._design;
      if (!isBlockDesign(design)) throw Error('Missing responsive pricing design');
      expect(resolveDesign(design, 'desktop').columns).toBe(3);
      expect(resolveDesign(design, 'tablet').columns).toBe(1);
      expect(resolveDesign(design, 'mobile')).toMatchObject({ columns: 1, padX: 16 });
      const quote = sections[ids.indexOf('section-quote')];
      expect(
        containsTemplate(quote, labels.catalog.types.quote, field, libraryLabels.en, labels)
      ).toBe(true);
    }
  });

  test(
    theme + ' keeps the original templates on older installations and rejects unsupported content',
    () => {
      const { pages, sections } = starterTemplates(field, theme, libraryLabels.en, services);
      const old = {
        ...field,
        block_types: field.block_types?.filter((b) => legacy.includes(b.name)),
      };
      for (const entry of [...pages.slice(0, 2), ...sections.slice(0, legacy.length)])
        expect(compatible(old, entry.blocks, legacy)).toBe(true);
      for (const entry of pages.slice(2)) {
        expect(compatible(old, entry.blocks)).toBe(false);
        expect(compatible(field, entry.blocks, legacy)).toBe(false);
        expect(compatible({ ...field, maxItems: 2 }, entry.blocks, supported)).toBe(false);
      }
      const pricing = pages[2].blocks.find((b) => b.type === 'pricing')!;
      expect(
        compatible(field, [{ ...pricing, items: [{ title: 'Plan', text: 'Details' }] }], supported)
      ).toBe(false);
      expect(
        compatible(field, [{ ...pricing, _design: { mobile: { tablet: { padY: 1 } } } }], supported)
      ).toBe(false);
      expect(compatible(field, [{ ...pricing, _design: { gap: 97 } }], supported)).toBe(false);
      const limited = structuredClone(field);
      limited
        .block_types!.find((b) => b.name === 'pricing')!
        .children.find((c) => c.name === 'items')!.maxItems = 1;
      expect(compatible(limited, [pricing])).toBe(false);
      const adapted = starterTemplates(limited, theme, libraryLabels.en, services).pages[2];
      expect(compatible(limited, adapted.blocks)).toBe(true);
      expect(adapted.blocks.find((b) => b.type === 'pricing')?.items).toHaveLength(1);
    }
  );
}

test('Studio never invents service slugs and both new layouts work without a catalog', () => {
  const field = studio.types.page.fields.find((f) => f.name === 'blocks') as FieldDefinition;
  const { pages, sections } = starterTemplates(field, 'studio', libraryLabels.ru, []);
  expect(compatible(field, pages[0].blocks)).toBe(false);
  for (const entry of pages.slice(1)) expect(compatible(field, entry.blocks)).toBe(true);
  for (const entry of sections.filter((s) => s.blocks[0].type === 'service_grid'))
    expect(compatible(field, entry.blocks)).toBe(false);
  const catalog = starterTemplates(field, 'studio', libraryLabels.ru, services);
  for (const entry of catalog.sections.filter((s) => s.blocks[0].type === 'service_grid'))
    expect(entry.blocks[0].services).toEqual(services);
});

test('template search uses content, translated block names and stable identifiers', () => {
  const field = standard.page.fields.find((f) => f.name === 'blocks') as FieldDefinition;
  const labels = libraryLabels.ru;
  const { pages, sections } = starterTemplates(field, 'default', labels, services);
  const ids = sectionIds(sections);
  const search = (q: string) =>
    sections.flatMap((entry, i) => (containsTemplate(entry, q, field, labels) ? [ids[i]] : []));
  expect(search('  МЕБЕЛЬ  вопросы ')).toEqual(['section-faq']);
  expect(search('цены')).toEqual(['section-pricing']);
  expect(search('faq')).toEqual(['section-faq']);
  expect(search('144A44')).toEqual([]);
  expect(containsTemplate(pages[2], 'Интерьера', field, labels)).toBe(true);
  expect(containsTemplate(pages[3], 'клёна', field, labels)).toBe(true);
});

test('local storage preserves legacy and adaptive layouts and rejects broken collections', () => {
  const key = 'mdhaps.visual.pages.v1:example';
  const field = standard.page.fields.find((f) => f.name === 'blocks') as FieldDefinition;
  const stored = [
    { name: 'Old', blocks: [{ type: 'hero', title: 'Hello', _design: { font: 'serif' } }] },
    starterTemplates(field, 'default', libraryLabels.ar, []).pages[2],
  ];
  const storage = { getItem: (id: string) => (id === key ? JSON.stringify(stored) : null) };
  const loaded = readTemplates(key, storage);
  expect(loaded).toEqual(stored);
  expect(readTemplates('different account', storage)).toEqual([]);
  expect(loaded.every((item) => compatible(field, item.blocks))).toBe(true);
  loaded[0].blocks[0].title = 'Changed';
  expect(readTemplates(key, storage)[0].blocks[0].title).toBe('Hello');
  expect(() => readTemplates(key, { getItem: () => '[{"name":"bad","blocks":[null]}]' })).toThrow();
});

test('site kits provide localized editable drafts for both installed themes', () => {
  const locales = Object.keys(libraryLabels) as Array<keyof typeof libraryLabels>;
  expect(siteIds).toEqual(['sora', 'loopline', 'bruma']);
  const slugs = new Set<string>();
  const palettes = new Set<string>();
  const compositions = new Set<string>();
  for (const id of siteIds) {
    const names = new Set<string>();
    for (const lang of locales) {
      const kit = siteKit(id, lang);
      names.add(kit.pages[0].name);
      expect(kit.pages).toHaveLength(3);
      expect(readStyles(kit.styles)).toEqual(kit.styles);
      expect(kitLabels[lang].title).toBeTruthy();
      const addresses = kit.pages.map((p) => p.slug);
      expect(validKitAddresses(addresses)).toBe(true);
      expect(draftPayload(kit, addresses).pages).toEqual(
        kit.pages.map(({ slug, name, blocks }) => ({ slug, fields: { title: name, blocks } }))
      );
      for (const { theme, fields, supported } of themes) {
        const schema = fields.find((f) => f.name === 'blocks') as FieldDefinition;
        for (const page of kit.pages) {
          slugs.add(page.slug);
          expect(page.blocks.length).toBeGreaterThanOrEqual(3);
          expect(
            compatible(schema, page.blocks, supported),
            [id, lang, page.slug, theme].join(' ')
          ).toBe(true);
        }
      }
      const composition = kit.pages[0].blocks;
      palettes.add(kit.styles.accent);
      compositions.add(composition.map((block) => block.type).join('/'));
      const group = composition.find((block) => block.type === 'container')!;
      if (!isBlockDesign(group._design)) throw Error('Expected a styled container');
      expect(group._design.columns).toBeUndefined();
      expect(group._design.tracks?.length).toBeGreaterThan(1);
      expect(group._design.tablet?.tracks).toEqual([1]);
      expect(group._design.mobile?.tracks).toEqual([1]);
    }
    expect(names.size).toBe(10);
  }
  expect(slugs.size).toBe(9);
  expect(palettes.size).toBe(3);
  expect(compositions.size).toBe(3);
});

test('kit installation sends only draft page data and never modifies the library', () => {
  const kit = siteKit('sora', 'en');
  const before = structuredClone(kit);
  const addresses = ['new-home', 'new-class', 'new-visit'];
  const body = draftPayload(kit, addresses);
  expect(body.pages.map((page) => page.slug)).toEqual(addresses);
  body.pages[0].fields.blocks[0].title = 'Changed';
  expect(kit).toEqual(before);
  for (const bad of ['', 'a/b', 'api?x=y', '-foo', 'a--b', 'Ж', 'a'.repeat(121), addresses[2]]) {
    expect(() => draftPayload(kit, [bad, ...addresses.slice(1)])).toThrow();
  }
  expect(validKitAddresses(addresses.slice(0, 2))).toBe(false);
});

test('nested template support checks the theme, depth, item limits and searchable text', () => {
  const field = standard.page.fields.find((f) => f.name === 'blocks') as FieldDefinition;
  const group = (...blocks: unknown[]) => ({ type: 'container', blocks });
  const quote = { type: 'quote', text: 'Hello', title: 'Nested' };
  const supported = ['container', 'quote'];
  const blocks = [group(group(quote))];
  expect(compatible(field, blocks, supported)).toBe(true);
  expect(containsTemplate({ name: 'Test', blocks }, 'nested hello', field, libraryLabels.en)).toBe(
    true
  );
  expect(compatible(field, blocks, ['container'])).toBe(false);
  expect(compatible(field, [group(...blocks)], supported)).toBe(false);
  expect(compatible(field, [group()], supported)).toBe(false);
  expect(compatible(field, [group(...Array(13).fill(quote))], supported)).toBe(false);
  expect(compatible(field, [group({ type: 'hero', title: 'No' })])).toBe(false);
});

test('install a site kit as drafts, follow a draft link and preview styles only on request', async ({
  page,
  request,
}) => {
  test.setTimeout(150_000);
  const headers = await apiHeaders(request);
  const schema = API_URL + '/api/content-types/page';
  const endpoint = API_URL + '/api/content/page/';
  const config = API_URL + '/api/settings/theme';
  const original = (await (await request.get(schema, { headers })).json()).fields.filter(
    (field: { source?: string }) => !field.source
  );
  const previous = (await (await request.get(config, { headers })).json()).globalStyles;
  const stamp = Date.now();
  const slugs = ['atelier', 'classes', 'visit'].map((s) => 'kit-' + s + '-' + stamp);
  const created: string[] = [];
  const styleWrites: string[] = [];
  const tool = (id: string) => page.getByTestId('visual-' + id);
  const canvas = page.locator('[data-visual-canvas]');
  const openKit = async (id: string) => {
    await tool('kits').locator('summary').click();
    await tool('kit-' + id).click();
  };
  page.on('request', (r) => {
    if (r.url() === config && !['GET', 'OPTIONS'].includes(r.method()))
      styleWrites.push(r.method());
  });
  await page.setViewportSize({ width: 1480, height: 1040 });
  await login(page);
  try {
    expect(
      (await request.put(schema, { headers, data: { fields: standard.page.fields } })).ok()
    ).toBeTruthy();
    await page.goto(ADMIN_URL + '/content/new?type=page');
    await page.locator('#field-title').fill('Site kit ' + stamp);
    await page.getByTestId('open-visual-editor').first().click();
    await expect(tool('tab-project')).toBeVisible();
    const initialStyle = await canvas.getAttribute('style');
    await openKit('sora');
    if (process.env.VISUAL_SCREENSHOTS)
      await page.screenshot({ path: path.join(process.env.VISUAL_SCREENSHOTS, 'kit-picker.png') });
    await tool('kit-page-0').click();
    await expect(canvas.locator('[data-visual-layout]').first()).toBeVisible();
    expect(await canvas.getAttribute('style')).toEqual(initialStyle);
    await tool('tab-library').click();
    await openKit('sora');
    await tool('kit-prepare').click();
    for (const [index, slug] of slugs.entries()) await tool('kit-slug-' + index).fill(slug);
    await tool('kit-slug-2').fill(slugs[0]);
    await expect(tool('kit-create')).toBeDisabled();
    await tool('kit-slug-2').fill('blog');
    await tool('kit-create').click();
    await expect(tool('kit-slug-2')).toHaveAttribute('aria-invalid', 'true');
    expect((await request.get(endpoint + slugs[0], { headers })).status()).toBe(404);
    await tool('kit-slug-2').fill(slugs[2]);
    const response = page.waitForResponse(
      (r) => r.request().method() === 'POST' && r.url() === endpoint + 'batch-drafts'
    );
    await tool('kit-create').click();
    const saved = await response;
    expect(saved.status()).toBe(201);
    created.push(...slugs);
    await expect(tool('kit-open-0')).toBeVisible();
    expect(await canvas.getAttribute('style')).toEqual(initialStyle);
    expect((await (await request.get(config, { headers })).json()).globalStyles).toEqual(previous);
    for (const [i, slug] of slugs.entries()) {
      const draft = await (await request.get(endpoint + slug, { headers })).json();
      expect(draft.status).toBe('draft');
      expect(draft.fields.title).toContain('Sora');
      expect((await request.get(endpoint + slug)).status()).toBe(404);
      await expect(tool('kit-open-' + i)).toHaveAttribute(
        'href',
        '/content/work?type=page&slug=' + slug + '&visual=1'
      );
    }
    const opened = page.context().waitForEvent('page');
    await tool('kit-open-1').click();
    const draftPage = await opened;
    try {
      await expect(draftPage.getByTestId('visual-editor')).toBeVisible();
      await expect(draftPage.locator('[data-visual-canvas] [data-block="pricing"]')).toBeVisible();
    } finally {
      await draftPage.close();
    }
    await tool('tab-content').click();
    await tool('tab-library').click();
    await openKit('loopline');
    await tool('kit-preview').click();
    await expect
      .poll(() =>
        canvas.evaluate((el) => (el as HTMLElement).style.getPropertyValue('--project-background'))
      )
      .toBe(siteKit('loopline', 'en').styles.background);
    expect((await (await request.get(config, { headers })).json()).globalStyles).toEqual(previous);
    expect(styleWrites).toEqual([]);
  } finally {
    for (const slug of created) await request.delete(endpoint + slug, { headers });
    expect((await request.put(schema, { headers, data: { fields: original } })).ok()).toBeTruthy();
  }
});

test('Studio and canvas share localized service cards and bounded lookups', async () => {
  const calls: string[][] = [];
  const addresses = Array.from({ length: 100 }, (_, i) => 'house-' + i);
  const page = async ({ slugs, locale }: { slugs: string[]; locale: string }) => {
    calls.push(slugs);
    expect(locale).toBe('ru');
    return {
      items: slugs.map((slug) =>
        slug === 'house-99'
          ? null
          : {
              slug,
              title: 'Дом',
              duration: 'от 12 недель',
            }
      ),
    };
  };
  const result = await readServiceCards(
    [...addresses, '-invalid', 'house-0', 'x'.repeat(256)],
    'ru',
    page
  );
  expect(calls).toEqual([addresses]);
  expect(result.get('house-0')?.duration).toBe('от 12 недель');
  expect(result.has('house-99')).toBe(false);
  calls.length = 0;
  await readServiceCards([...addresses, 'extra'], 'ru', page);
  expect(calls).toEqual([addresses, ['extra']]);
});

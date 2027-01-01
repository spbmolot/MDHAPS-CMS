import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

import { describe, expect, it } from 'vitest';

import basic from '../../themes/default/theme.json';
import studio from '../../themes/studio/theme.json';
import { createProject, defaults, starters } from '../create-cms-theme/src/project';

import {
  defaultManifest,
  getSlotProps,
  toTailwindConfig,
  validateManifest,
  validateRuntimeManifest,
} from './src';
import type { RuntimeThemeManifest } from './src';

describe('Theme Kit formats', () => {
  it('preserves nested slot values and infers the generated Tailwind configuration', () => {
    const props = { label: 'Header', links: [{ href: '/news' }], compact: false };
    const header = { component: 'Header', props };
    const manifest = { ...defaultManifest, slots: { ...defaultManifest.slots, header } };
    expect(getSlotProps(manifest, 'header')).toEqual(props);
    expect(getSlotProps(manifest, 'missing')).toEqual({});
    const { tokens } = manifest;
    const { extend } = toTailwindConfig(tokens).theme;
    expect(extend.colors.primary).toBe(tokens.colors.brand.primary);
    expect(extend.fontFamily.sans).toEqual([tokens.typography.fontFamily.sans]);
    expect(extend.screens).toEqual(tokens.breakpoints);
  });

  it('preserves the original design manifest format and warnings', () => {
    expect(validateManifest(defaultManifest).valid).toBe(true);
    expect(
      validateManifest({ ...defaultManifest, slots: {} }).errors.map((issue) => issue.path)
    ).toContain('slots.main');
    const meta = { ...defaultManifest.meta, author: undefined };
    expect(
      validateManifest({ ...defaultManifest, meta }).warnings.map((issue) => issue.path)
    ).toContain('meta.author');
    expect(validateRuntimeManifest(defaultManifest).valid).toBe(false);
    expect(validateManifest({ ...basic, ...defaultManifest }).valid).toBe(false);
  });

  it.each([basic, studio])('reads installed theme $name', (theme) => {
    expect(validateManifest(theme)).toEqual({ valid: true, errors: [], warnings: [] });
    expect(validateRuntimeManifest(theme).valid).toBe(true);
  });

  it.each(starters)('reads an actual generated $id project', async ({ id, kind }) => {
    const root = await mkdtemp(join(tmpdir(), 'mdhaps-theme-'));
    const dir = join(root, 'my-site');
    try {
      await createProject(dir, defaults('my-site', id));
      const theme: RuntimeThemeManifest = JSON.parse(
        await readFile(join(dir, 'theme.json'), 'utf8')
      );
      expect(validateManifest(theme)).toEqual({ valid: true, errors: [], warnings: [] });
      expect(validateRuntimeManifest(theme).valid).toBe(true);
      expect(theme.previewRoutes?.[kind]).toContain('[slug]');
    } finally {
      await rm(root, { recursive: true, force: true });
    }
  });

  it.each([null, false, [], {}, 'invalid'])('rejects an invalid manifest %j', (value) => {
    expect(validateManifest(value).valid).toBe(false);
    expect(validateRuntimeManifest(value).valid).toBe(false);
  });

  it.each([
    { name: '  ' },
    { version: 'latest' },
    { requires: { cms: '>=1.8' } },
    { requires: { sdk: '^01.0.0' } },
    { requires: { cms: '<2.0.0 || >=3.0.0' } },
    { requires: { pluginApi: '1.0.0' } },
    { requires: { capabilities: ['hooks'] } },
    { requires: [] },
    { mdhapsVersion: '*' },
    { locales: [] },
    { locales: ['ru', 'ru'] },
    { pageBlocks: 'hero' },
    { reservedSlugs: ['../admin'] },
    { previewRoutes: { 'bad/name': '/[slug]' } },
  ])('locates invalid runtime fields %j', (fields) => {
    const result = validateManifest({ ...basic, ...fields });
    expect(result.valid).toBe(false);
    expect(result.errors[0].path.split('.')[0]).toBe(Object.keys(fields)[0]);
  });

  it.each([
    'https://example.org/[slug]',
    '//example.org/[slug]',
    '/[slug]?url=external',
    '/[locale]/[slug]?lang=[locale]',
    '/[locale]/AdMiN/[slug]',
    '/api/[slug]',
    '/uploads/[slug]',
    '/_next/[slug]',
    '/../[slug]',
    '/posts',
  ])('rejects unsafe preview template %s', (route) => {
    expect(validateManifest({ ...studio, previewRoutes: { page: route } }).errors[0].path).toBe(
      'previewRoutes.page'
    );
  });
});

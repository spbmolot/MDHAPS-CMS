import { existsSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';

import { createProject, defaults, parseOptions, starters } from '../src/project';

let work: string;
beforeEach(() => {
  work = mkdtempSync(join(tmpdir(), 'mdhaps-project-'));
});
afterEach(() => rmSync(work, { recursive: true, force: true }));

describe('create-cms-theme', () => {
  it('keeps the original noninteractive command usable', () => {
    expect(parseOptions(['--defaults', 'my-theme'])).toMatchObject({
      starter: 'agency',
      typescript: true,
      tailwind: true,
    });
  });
  it('refuses unknown projects, reserved names, paths and extra flags', () => {
    for (const name of [
      '',
      '../oops',
      'a/b',
      'x\\y',
      'D:drive',
      'con',
      'lpt1',
      'uploads',
      '--flags',
    ]) {
      expect(() => defaults(name, 'agency')).toThrow();
    }
    for (const args of [
      ['--starter'],
      ['--starter', 'other'],
      ['--starter', 'agency', '--starter', 'catalog'],
      ['--force'],
    ]) {
      expect(() => parseOptions(['--defaults', 'site', ...args])).toThrow();
    }
  });
  it.each(starters)(
    'writes the $id project in both language modes',
    async ({ id, kind, route }) => {
      for (const typescript of [true, false]) {
        const name = id + (typescript ? '-ts' : '-js');
        const dir = join(work, name);
        const read = (filename: string) => readFileSync(join(dir, filename), 'utf8');
        const config = defaults(name, id);
        await createProject(dir, { ...config, typescript, tailwind: !typescript });
        const manifest = JSON.parse(read('theme.json'));
        const fixture = JSON.parse(read('starter.json'));
        expect(fixture.starter).toEqual(id);
        expect(fixture.type).toEqual(kind);
        expect(manifest.locales).toHaveLength(10);
        expect(manifest.previewRoutes[kind]).toBe('/[locale]/' + route + '/[slug]');
        expect(manifest.requires).toMatchObject({
          cms: '>=1.8.0 <2.1.0',
          api: '>=1.8.0 <2.1.0',
          sdk: '>=1.0.0 <2.0.0',
        });
        expect(manifest.requires.capabilities).toContain('forms');
        expect(read('README.md')).not.toContain('__STARTER__');
        expect(read('tools/starter.mjs')).toContain('apply');
        expect(read('.gitignore')).toContain('.mdhaps-starter*');
        expect(existsSync(join(dir, 'tsconfig.json'))).toBe(typescript);
        expect(existsSync(join(dir, 'tailwind.config.js'))).toBe(!typescript);
        const source = read('src/app/[[...path]]/page.' + (typescript ? 'tsx' : 'jsx'));
        expect(source.includes('type PageProps')).toBe(typescript);
        expect(source).not.toMatch(/\/\*(ts:|:)/);
        for (const sample of [...fixture.pages, ...fixture.items]) {
          for (const code of fixture.locales) expect(sample[code]?.title?.trim()).toBeTruthy();
        }
      }
    }
  );
  it('leaves an existing target and its contents alone', async () => {
    const dir = join(work, 'author');
    writeFileSync(dir, 'original');
    await expect(createProject(dir, defaults('author', 'agency'))).rejects.toMatchObject({
      code: 'EEXIST',
    });
    expect(readFileSync(dir, 'utf8')).toBe('original');
    expect(readdirSync(work)).toEqual(['author']);
  });
});

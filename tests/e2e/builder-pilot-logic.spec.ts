import { expect, test } from '@playwright/test';

import { BuilderRun, builderReport, validSiteCode } from '../../core/admin/lib/builderPilot';
import {
  draftBase,
  matchesBase,
  pendingDraft,
  removeDraft,
  staleTranslation,
  storeDraft,
  type DraftView,
} from '../../core/admin/lib/editorialDraft';

test('an editorial code is a short alias shared with the other control studies', () => {
  for (const code of [
    '',
    'someone@example.com',
    '3invalid',
    'org.name',
    'org name',
    'a'.repeat(33),
  ])
    expect(validSiteCode(code)).toBe(false);
  expect(validSiteCode('desk-3')).toBe(true);
  expect(new BuilderRun('desk-3', 'control').finish(null)).toMatchObject({
    site: 'desk-3',
    source: 'control',
    blocks: 0,
  });
});

test('the section counter follows edits, but never infers reuse from equal content', () => {
  const run = new BuilderRun('journal', 'synthetic');
  const block = { title: 'Sensitive name', type: 'hero' };
  const copy = structuredClone(block);
  run.mark(block);
  expect(run.finish([copy]).reused_sections).toBe(0);
  const next = { ...block, title: 'Edited' };
  run.edited(block, next);
  const measurement = run.finish([copy, next]);
  expect(measurement).toMatchObject({ blocks: 2, reused_sections: 1 });
  expect(run.finish([]).reused_sections).toBe(0);
  const other = new BuilderRun('studio', 'pilot').finish([block]);
  expect(other.session_id).not.toEqual(measurement.session_id);
  expect(other.reused_sections).toBe(0);
  const data = new FormData();
  data.set('cost-private', 'Sensitive name');
  data.set('slug', 'Sensitive name');
  data.set('preview', 'unchecked');
  const report = builderReport(measurement, data);
  expect(report).toMatchObject({
    site: 'journal',
    source: 'synthetic',
    costs: [],
    preview_checks: 0,
    preview_mismatches: 0,
    import_attempts: 0,
    import_failures: 0,
  });
  expect(JSON.stringify(report)).not.toContain('Sensitive name');
  data.set('preview', 'match');
  expect(builderReport(measurement, data)).toMatchObject({
    preview_checks: 1,
    preview_mismatches: 0,
  });
});

const localized = { id: 'translation', version: 2, fields: { title: 'Latest' }, source: null };
const view: DraftView = {
  live: { fields: { title: 'Published' }, meta: {} },
  revision: {
    fields: { title: 'Revision', secret: 42 },
    meta: { description: 'Draft' },
    translations: { ru: { ...localized, fields: { title: 'Old' }, version: 1 } },
  },
  base_version: 5,
  latest: { id: 'revision', lock: 3 },
  languages: { ru: localized },
};
const fields = [{ name: 'title' }];

test('recovery compares the latest live translation and the exact revision lock', () => {
  expect(staleTranslation(view, 'ru')).toBe(true);
  expect(draftBase(view, 'ru', fields).base.fields).toEqual({ title: 'Old' });
  const comparison = draftBase(view, 'ru', fields, true);
  expect(comparison).toMatchObject({
    id: 'revision',
    lock: 3,
    version: 5,
    translation_id: 'translation',
    translation_version: 2,
    base: { fields: { title: 'Latest' }, meta: {} },
  });
  const copy = { ...comparison, draft: comparison.base };
  expect(matchesBase(copy, comparison)).toBe(true);
  expect(matchesBase({ ...copy, lock: 4 }, comparison)).toBe(false);
  expect(matchesBase({ ...copy, translation_id: 'recreated' }, comparison)).toBe(false);
  expect(matchesBase({ lang: 'ru', version: 5, draft: comparison.base }, comparison)).toBe(false);
  const deleted = draftBase({ ...view, languages: {} }, 'ru', fields, true);
  expect(deleted.translation_id).toBeNull();
  expect(deleted.base).toEqual({ fields: { title: 'Revision' }, meta: {} });
  expect(draftBase(view, '', fields).base).toEqual({
    fields: view.revision!.fields,
    meta: view.revision!.meta,
  });
});

test('two tabs cannot acknowledge or discard one another’s newer recovery copies', () => {
  const descriptor = Object.getOwnPropertyDescriptor(globalThis, 'localStorage');
  const storage: Record<string, string> = { 'key:corrupt': '{', 'key-other': '{}' };
  const api = {
    getItem: (key: string) => storage[key] ?? null,
    setItem: (key: string, value: string) => {
      storage[key] = value;
    },
    removeItem: (key: string) => {
      delete storage[key];
    },
  };
  Object.defineProperty(globalThis, 'localStorage', {
    configurable: true,
    value: Object.assign(storage, api),
  });
  try {
    const base = draftBase(view, '', fields);
    const copy = { ...base, draft: base.base };
    const original = storeDraft('key', copy, null);
    const first = storeDraft('key', { ...copy, review: true }, original);
    const second = storeDraft('key', copy, original);
    expect(first.key).not.toBe(second.key);
    removeDraft(original);
    expect(pendingDraft('key')).toEqual(first);
    removeDraft(first);
    expect(pendingDraft('key')).toEqual(second);
    removeDraft(second);
    expect(pendingDraft('key')).toBeNull();
  } finally {
    if (descriptor) Object.defineProperty(globalThis, 'localStorage', descriptor);
    else Reflect.deleteProperty(globalThis, 'localStorage');
  }
});

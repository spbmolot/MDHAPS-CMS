import { isObject, type FieldValues } from './fieldValues';

export type Draft = { fields: FieldValues; meta: FieldValues };
export type Localized = {
  fields: FieldValues;
  source: FieldValues | null;
  id: string | null;
  version: number | null;
};
export type DraftView = {
  latest: { id: string; lock: number } | null;
  revision: (Draft & { translations: Record<string, Localized> }) | null;
  live: Draft;
  base_version: number;
  languages: Record<string, Localized>;
};
export type DraftBase = {
  lang: string;
  id: string | null;
  lock: number | null;
  version: number;
  translation_id: string | null;
  translation_version: number | null;
  base: Draft;
};

// Old browser copies lack the lock, translation identity and original fields.
// Keep their text available, but always require an explicit comparison.
type LocalCopy = Pick<DraftBase, 'lang' | 'version'> &
  Partial<DraftBase> & { draft: Draft; review?: boolean };
export type StoredDraft = { key: string; copy: LocalCopy };

export function staleTranslation(view: DraftView, code: string) {
  const part = view.revision?.translations[code];
  const live = view.languages[code];
  return !!part && (part.id !== live?.id || part.version !== live?.version);
}

export function draftBase(
  view: DraftView,
  code: string,
  translatable: readonly { name: string }[],
  compareLive = false
): DraftBase {
  const main = view.revision || view.live;
  const live = view.languages[code];
  let base = { fields: main.fields, meta: main.meta };
  if (code) {
    const translation =
      compareLive && staleTranslation(view, code)
        ? live
        : view.revision?.translations[code] || live;
    const fields =
      translation && Object.keys(translation.fields).length
        ? translation.fields
        : Object.fromEntries(
            translatable
              .filter((f) => f.name in main.fields)
              .map((f) => [f.name, main.fields[f.name]])
          );
    base = { fields, meta: {} };
  }
  return {
    base,
    lang: code,
    version: view.base_version,
    id: view.latest?.id ?? null,
    lock: view.latest?.lock ?? null,
    translation_id: live?.id ?? null,
    translation_version: live?.version ?? null,
  };
}

export function matchesBase(copy: LocalCopy, current: DraftBase) {
  return (
    copy.lang === current.lang &&
    copy.version === current.version &&
    copy.id === current.id &&
    copy.lock === current.lock &&
    copy.translation_id === current.translation_id &&
    copy.translation_version === current.translation_version &&
    JSON.stringify(copy.base) === JSON.stringify(current.base)
  );
}

function validDraft(value: unknown): value is Draft {
  return isObject(value) && isObject(value.fields) && isObject(value.meta);
}

export function pendingDraft(prefix: string): StoredDraft | null {
  try {
    for (const key of Object.keys(localStorage)) {
      if (key !== prefix && !key.startsWith(prefix + ':')) continue;
      try {
        const copy = JSON.parse(localStorage.getItem(key) || 'null');
        if (
          typeof copy?.lang === 'string' &&
          validDraft(copy.draft) &&
          (copy.base === undefined || validDraft(copy.base))
        ) {
          return { key, copy };
        }
      } catch {
        // A corrupt entry must not hide other recoverable tabs.
      }
    }
  } catch {
    // Storage may be disabled.
  }
  return null;
}

// Each open tab owns its changes. A save in a second tab must never remove
// the offline copy from the first, even if both opened the same recovery UI.
export function storeDraft(
  prefix: string,
  copy: LocalCopy,
  previous: StoredDraft | null
): StoredDraft {
  let key = previous?.key;
  try {
    if (!key || localStorage.getItem(key) !== JSON.stringify(previous?.copy)) {
      key = prefix + ':' + Date.now() + '-' + Math.random().toString(36).slice(2);
    }
    localStorage.setItem(key, JSON.stringify(copy));
  } catch {
    // Keep the in-memory copy and server autosave when storage is unavailable.
  }
  return { key: key ?? prefix, copy };
}

export function removeDraft({ key, copy }: StoredDraft) {
  try {
    if (localStorage.getItem(key) === JSON.stringify(copy)) localStorage.removeItem(key);
  } catch {
    // Storage may have become unavailable since the last edit.
  }
}

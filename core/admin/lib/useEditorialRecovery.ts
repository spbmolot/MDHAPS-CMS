'use client';

import { useRef, useState } from 'react';
import { linkedDraft } from './blockIdentity';
import type { FieldDefinition } from './contentTypes';
import {
  draftBase,
  pendingDraft,
  removeDraft,
  staleTranslation,
  storeDraft,
  type Draft,
  type DraftView,
  type StoredDraft,
} from './editorialDraft';

/** One instance per account, content type and slug. The server owns revision locks. */
export function useEditorialRecovery(
  key: string,
  view: DraftView | undefined,
  translatable: FieldDefinition[],
  canWrite: (code: string) => boolean,
  clearError: () => void
) {
  const [draft, setDraft] = useState<Draft>({ fields: {}, meta: {} });
  const [lang, setLang] = useState('');
  const [dirty, setDirty] = useState(false);
  const [review, setReview] = useState(false);
  const [local, setLocal] = useState<StoredDraft | null>(null);
  const pending = useRef<StoredDraft | null>(null);
  const generation = useRef(0);
  const stamp = () => generation.current;
  const checkLocal = () => setLocal(pendingDraft(key));

  function populate(current: DraftView, code: string, at = stamp()) {
    if (at !== stamp()) return;
    const { base } = draftBase(current, code, translatable);
    setDraft(
      code
        ? {
            ...base,
            fields: linkedDraft(
              translatable,
              (current.revision || current.live).fields,
              base.fields
            ),
          }
        : base
    );
    setLang(code);
    setDirty(false);
    setReview(false);
  }

  function edit(next: Draft, code = lang, needsReview = pending.current?.copy.review) {
    if (!view || !canWrite(code)) return;
    generation.current++;
    setDraft(next);
    setLang(code);
    setDirty(true);
    setReview(!!needsReview);
    clearError();
    pending.current = storeDraft(
      key,
      {
        ...(pending.current?.copy ?? draftBase(view, code, translatable)),
        draft: next,
        review: needsReview,
      },
      pending.current ?? local
    );
    setLocal(null);
  }

  function conflict(current: DraftView) {
    // Only interrupt editing once the server's comparison has actually loaded.
    populate(current, '');
    setLocal(pending.current);
    pending.current = null;
  }

  function acknowledge(current: DraftView, at: number) {
    const saved = pending.current;
    if (!saved) return;
    if (at === stamp()) {
      removeDraft(saved);
      pending.current = null;
      checkLocal();
    } else if (!staleTranslation(current, saved.copy.lang)) {
      // Keystrokes during this save now build on our acknowledged revision.
      pending.current = storeDraft(
        key,
        { ...draftBase(current, saved.copy.lang, translatable), draft: saved.copy.draft },
        saved
      );
      setReview(false);
    }
  }

  function recover(next: Draft, needsReview: boolean) {
    // Only the comparison UI can rebase a conflicting copy.
    if (local) edit(next, local.copy.lang, needsReview);
  }

  function discard() {
    if (local) removeDraft(local);
    checkLocal();
  }

  return {
    draft,
    lang,
    dirty,
    local,
    review,
    comparison: local && view ? draftBase(view, local.copy.lang, translatable, true) : null,
    saveBase: () => pending.current?.copy,
    stamp,
    checkLocal,
    populate,
    edit,
    acknowledge,
    conflict,
    recover,
    discard,
  };
}

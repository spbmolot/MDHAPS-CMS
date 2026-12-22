'use client';

import { useEffect, useState } from 'react';
import {
  Check,
  Copy,
  Folder,
  FolderPlus,
  Images,
  Pencil,
  RefreshCw,
  Trash2,
  X,
} from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import { useAccess } from '@/lib/access';
import { apiFetch } from '@/lib/api';
import { btnSm, btnSmDanger, btnSmSecondary, checkboxClass, inputSmClass } from '@/components/ui';
import { libraryLabels } from './labels';

type Kind = 'folder' | 'collection';
export type Scope = { kind: Kind; name: string } | null;
type Group = { name: string; count: number };
type Groups = { folders: Group[]; collections: Group[]; unindexed: number };
type BatchAction = 'move' | 'add' | 'remove' | 'webp';
type Props = {
  scope: Scope;
  changeScope: (scope: Scope) => void;
  duplicates: boolean;
  setDuplicates: (value: boolean) => void;
  selected: string[];
  setSelected: (ids: string[]) => void;
  editable: string[];
  busy: boolean;
  setBusy: (value: boolean) => void;
  disabled: boolean;
  revision: number;
  reload: () => void;
};

const submitClass = btnSm + ' bg-primary text-primary-foreground hover:bg-primary-hover';

export default function LibraryToolbar({
  scope,
  changeScope,
  duplicates,
  setDuplicates,
  selected,
  setSelected,
  editable,
  busy,
  setBusy,
  disabled,
  revision,
  reload,
}: Props) {
  const { locale, t } = useI18n();
  const l = libraryLabels[locale];
  const { can } = useAccess();
  const manage = can('media:write');
  const [groups, setGroups] = useState<Groups>({ folders: [], collections: [], unindexed: 0 });
  const [editor, setEditor] = useState<'new' | 'rename' | null>(null);
  const [kind, setKind] = useState<Kind>('folder');
  const [name, setName] = useState('');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [destination, setDestination] = useState('');
  const active = scope?.name ? scope : null;
  const pretty = (n: number) => n.toLocaleString(locale);

  useEffect(() => {
    const controller = new AbortController();
    async function readGroups() {
      try {
        const response = await apiFetch('/api/media/library/groups', { signal: controller.signal });
        if (!response.ok) throw new Error();
        const data: Groups = await response.json();
        if (!controller.signal.aborted) setGroups(data);
      } catch {
        if (!controller.signal.aborted) setError(l.failed);
      }
    }
    void readGroups();
    return () => controller.abort();
  }, [revision, l.failed]);

  function reset() {
    setDestination('');
    setMessage('');
    setError('');
    setEditor(null);
  }

  async function perform(action: () => Promise<void>) {
    if (busy || disabled) return;
    setBusy(true);
    setMessage('');
    setError('');
    try {
      await action();
    } catch (e) {
      const status = e instanceof Response ? e.status : 0;
      setError(status === 409 ? l.taken : status === 422 && editor ? l.invalid : l.failed);
    } finally {
      setBusy(false);
    }
  }

  async function mutate(path: string, body: unknown, method = 'POST') {
    const response = await apiFetch('/api/media/library/' + path, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    if (!response.ok) throw response;
    return response.json();
  }

  async function saveGroup(remove = false) {
    if (remove && !window.confirm(l.confirmDelete)) return;
    await perform(async () => {
      const creating = !remove && editor === 'new';
      const saved = creating
        ? await mutate('groups', { kind, name })
        : await mutate('groups', { ...active, rename_to: remove ? null : name }, 'PUT');
      reset();
      changeScope(remove ? null : { kind, name: saved.name });
    });
  }

  function summary(done: number, skipped: number) {
    return l.done + ' ' + pretty(done) + (skipped ? ' · ' + l.skipped + ' ' + pretty(skipped) : '');
  }

  async function scan() {
    await perform(async () => {
      let cursor = '';
      let done = 0;
      let skipped = 0;
      do {
        const batch = await mutate('scan?after=' + encodeURIComponent(cursor), {});
        cursor = batch.after;
        done += batch.scanned - batch.skipped;
        skipped += batch.skipped;
        setMessage(summary(done, skipped));
      } while (cursor);
      reload();
    });
  }

  async function apply(action: BatchAction, target?: string | null) {
    await perform(async () => {
      const { processed, skipped } = await mutate('batch', { action, ids: selected, target });
      setDestination('');
      setMessage(summary(processed, skipped.length));
      setSelected(skipped);
      reload();
    });
  }

  function place() {
    if (destination === 'root') void apply('move', null);
    else if (destination.startsWith('folder:')) void apply('move', destination.slice(7));
    else if (destination.startsWith('collection:')) void apply('add', destination.slice(11));
  }

  const options = (list: Group[], type: Kind) =>
    list.map((group) => (
      <option key={group.name} value={type + ':' + group.name}>
        {group.name} ({pretty(group.count)})
      </option>
    ));
  return (
    <div className="border-b border-border px-4 py-3 sm:px-6">
      <fieldset disabled={busy || disabled} className="min-w-0 space-y-3">
        <div className="flex min-w-0 flex-wrap items-center gap-2">
          <label className="relative flex w-full min-w-0 flex-1 basis-48 items-center sm:max-w-72">
            {scope?.kind === 'collection' ? (
              <Images size={16} aria-hidden className="absolute start-3 text-primary" />
            ) : (
              <Folder size={16} aria-hidden className="absolute start-3 text-primary" />
            )}
            <select
              data-testid="library-scope"
              aria-label={l.folders + ' · ' + l.collections}
              className={inputSmClass + ' min-w-0 !ps-9'}
              value={scope ? scope.kind + ':' + scope.name : ''}
              onChange={(event) => {
                reset();
                const value = event.target.value;
                changeScope(
                  !value
                    ? null
                    : value.startsWith('folder:')
                      ? { kind: 'folder', name: value.slice(7) }
                      : { kind: 'collection', name: value.slice(11) }
                );
              }}
            >
              <option value="">{l.scope}</option>
              <option value="folder:">{l.root}</option>
              <optgroup label={l.folders}>{options(groups.folders, 'folder')}</optgroup>
              <optgroup label={l.collections}>{options(groups.collections, 'collection')}</optgroup>
            </select>
          </label>
          {manage && (
            <>
              <button
                type="button"
                data-testid="library-new"
                className={btnSmSecondary}
                onClick={() => {
                  reset();
                  setEditor('new');
                  setKind('folder');
                  setName('');
                }}
              >
                <FolderPlus size={16} aria-hidden />
                {l.newGroup}
              </button>
              {active && (
                <>
                  <button
                    type="button"
                    data-testid="library-rename"
                    title={l.rename}
                    aria-label={l.rename}
                    className={btnSmSecondary}
                    onClick={() => {
                      reset();
                      setEditor('rename');
                      setKind(active.kind);
                      setName(active.name);
                    }}
                  >
                    <Pencil size={16} aria-hidden />
                  </button>
                  <button
                    type="button"
                    data-testid="library-delete-group"
                    title={t('common.delete')}
                    aria-label={t('common.delete') + ' ' + active.name}
                    className={btnSmDanger}
                    onClick={() => void saveGroup(true)}
                  >
                    <Trash2 size={16} aria-hidden />
                  </button>
                </>
              )}
            </>
          )}
          <button
            type="button"
            data-testid="library-duplicates"
            aria-pressed={duplicates}
            className={(duplicates ? submitClass : btnSmSecondary) + ' sm:ms-auto'}
            onClick={() => {
              reset();
              setDuplicates(!duplicates);
            }}
          >
            <Copy size={15} aria-hidden />
            {l.duplicates}
          </button>
          {manage && groups.unindexed > 0 && (
            <button
              type="button"
              data-testid="library-scan"
              className={btnSmSecondary}
              onClick={scan}
            >
              <RefreshCw size={15} aria-hidden />
              {l.scan} ({pretty(groups.unindexed)})
            </button>
          )}
        </div>
        {manage && editor && (
          <form
            aria-label={editor === 'new' ? l.newGroup : l.rename}
            className="flex flex-wrap items-center gap-2 rounded-xl bg-surface-muted p-3"
            onSubmit={(e) => {
              e.preventDefault();
              void saveGroup();
            }}
          >
            {editor === 'new' && (
              <select
                className={inputSmClass + ' min-w-0 sm:!w-auto'}
                aria-label={l.newGroup}
                data-testid="library-kind"
                value={kind}
                onChange={(e) => setKind(e.target.value as Kind)}
              >
                <option value="folder">{l.folder}</option>
                <option value="collection">{l.collection}</option>
              </select>
            )}
            <input
              className={inputSmClass + ' min-w-0 flex-1 basis-36'}
              placeholder={l.name}
              aria-label={l.name}
              data-testid="library-name"
              required
              maxLength={100}
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
            <button
              type="submit"
              data-testid="library-save-group"
              disabled={!name.trim()}
              className={submitClass}
            >
              {editor === 'new' ? t('common.create') : t('common.save')}
            </button>
            <button type="button" className={btnSmSecondary} onClick={reset}>
              {t('common.cancel')}
            </button>
          </form>
        )}
        {editable.length > 0 && (
          <div
            className={
              'flex flex-wrap items-center gap-2 text-sm ' +
              (selected.length ? 'rounded-xl bg-primary/5 p-3' : 'text-muted')
            }
          >
            <label className="flex cursor-pointer items-center gap-2">
              <input
                type="checkbox"
                className={checkboxClass}
                data-testid="library-select-page"
                checked={selected.length === editable.length}
                onChange={(e) => {
                  setSelected(e.target.checked ? editable : []);
                  setDestination('');
                  setMessage('');
                }}
              />
              {selected.length ? l.selected + ' ' + pretty(selected.length) : l.page}
            </label>
            {selected.length > 0 && (
              <>
                <select
                  className={inputSmClass + ' min-w-0 flex-1 basis-44 sm:max-w-64'}
                  data-testid="library-destination"
                  value={destination}
                  aria-label={l.move + ' · ' + l.add}
                  onChange={(event) => setDestination(event.target.value)}
                >
                  <option value="">
                    {l.move} / {l.add}
                  </option>
                  <optgroup label={l.move}>
                    <option value="root">{l.root}</option>
                    {options(groups.folders, 'folder')}
                  </optgroup>
                  <optgroup label={l.add}>{options(groups.collections, 'collection')}</optgroup>
                </select>
                <button
                  type="button"
                  className={submitClass}
                  disabled={!destination}
                  data-testid="library-apply"
                  onClick={place}
                >
                  <Check size={15} aria-hidden />
                  {t('common.save')}
                </button>
                {active?.kind === 'collection' && (
                  <button
                    type="button"
                    data-testid="library-remove"
                    className={btnSmSecondary}
                    onClick={() => apply('remove', active.name)}
                  >
                    {l.remove}
                  </button>
                )}
                <button
                  type="button"
                  data-testid="library-webp"
                  className={btnSmSecondary}
                  onClick={() => apply('webp')}
                >
                  <RefreshCw size={15} aria-hidden />
                  {l.webp}
                </button>
                <button
                  type="button"
                  aria-label={t('common.cancel')}
                  className={btnSmSecondary}
                  onClick={() => {
                    reset();
                    setSelected([]);
                  }}
                >
                  <X size={16} aria-hidden />
                </button>
              </>
            )}
          </div>
        )}
      </fieldset>
      {error && (
        <p role="alert" className="mt-3 text-sm text-danger">
          {error}
        </p>
      )}
      {!error && (busy || message) && (
        <p role="status" data-testid="library-result" className="mt-3 text-sm text-muted">
          {busy ? l.busy + ' ' : ''}
          {message}
        </p>
      )}
    </div>
  );
}

'use client';

import { useEffect, useState, useRef } from 'react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import {
  ArrowLeft,
  Check,
  Clock,
  History,
  Inbox as InboxIcon,
  NotebookPen,
  Save,
  Send,
} from 'lucide-react';
import { editorGrid, editorPanel } from '@/components/ContentSettings';
import ContentFields, { ContentReadOnly } from '@/components/ContentFields';
import { Discussions } from '@/components/editor-tools/Discussions';
import EditorialRecovery from '@/components/EditorialRecovery';
import {
  NumberReview,
  numberReviewLabels,
  type NumberCheck,
} from '@/components/translation-center/NumberReview';
import TranslationAlert from '@/components/translation-center/TranslationAlert';
import { announceTranslationChange } from '@/lib/translationUpdates';
import { staleTranslation, type Draft, type Localized } from '@/lib/editorialDraft';
import { useEditorialRecovery } from '@/lib/useEditorialRecovery';
import { sameSourceField } from '@/lib/blockIdentity';
import {
  badgeAccent,
  badgeMuted,
  badgePrimary,
  badgeSuccess,
  badgeWarning,
  cardClass,
  inputClass,
  labelClass,
  btnPrimary,
  btnSecondary,
  alertError,
  alertWarning,
  pageTitleClass,
} from '@/components/ui';
import { useAccess } from '@/lib/access';
import { approvalCopy } from '@/lib/approvalCopy';
import { apiFetch } from '@/lib/api';
import { parseApiErrorResponse } from '@/lib/apiError';
import { useContentType } from '@/lib/contentTypes';
import { translatableTypes } from '@/lib/fieldValues';
import { useT, useI18n } from '@/lib/i18n';
import { EditionPreview } from '@/components/EditionPreview';

type State =
  | 'editing'
  | 'review'
  | 'changes'
  | 'approved'
  | 'scheduled'
  | 'published'
  | 'discarded'
  | 'superseded';
type Summary = {
  id: string;
  number: number;
  lock: number;
  state: State;
  author: string;
  assignee: string | null;
  reviewer: string | null;
  publish_at: string | null;
  note: string | null;
  published_version: number | null;
  base_version: number;
};
type Revision = Summary &
  Draft & {
    translations: Record<string, Localized & { source_revision: number }>;
    source_revision: number;
  };
type Workspace = {
  content_id: string;
  latest: Summary | null;
  revision: Revision | null;
  live: Draft;
  live_published: boolean;
  base_version: number;
  can_edit: boolean;
  require_independent_review?: boolean;
  can_approve?: boolean;
  review_valid?: boolean;
  languages: Record<
    string,
    Localized & {
      name: string;
      source_version: number | null;
      published: boolean;
      meta: Draft['meta'];
    }
  >;
  history: Pick<Summary, 'id' | 'number' | 'state'>[];
  people: { id: string; name: string }[];
};

function Status({ state }: { state: State }) {
  const t = useT();
  const label =
    state === 'published'
      ? t('common.published')
      : state === 'discarded' || state === 'superseded'
        ? t('editorial.history')
        : t(`editorial.${state}`);
  const badges = {
    editing: badgePrimary,
    review: badgeAccent,
    changes: badgeWarning,
    approved: badgeSuccess,
    scheduled: badgeAccent,
    published: badgeSuccess,
    discarded: badgeMuted,
    superseded: badgeMuted,
  };
  return (
    <span className={badges[state]}>
      <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden />
      {label}
    </span>
  );
}

const inboxStates = ['editing', 'review', 'changes', 'approved', 'scheduled'] as const;
type InboxPage = {
  items: (Summary & { slug: string; type: string; title: string })[];
  next_cursor: string | null;
};

function Inbox() {
  const { t, locale } = useI18n();
  const { account } = useAccess();
  const [state, setState] = useState('');
  const [mine, setMine] = useState(false);
  const [cursors, setCursors] = useState<string[]>([]);
  const [result, setResult] = useState<InboxPage>();
  const [failed, setFailed] = useState(false);
  const [reload, setReload] = useState(0);
  const cursor = cursors.at(-1);
  useEffect(() => {
    const controller = new AbortController();
    const params = new URLSearchParams({ paged: 'true', limit: '30' });
    if (cursor) params.set('cursor', cursor);
    if (state) params.set('state', state);
    if (mine) params.set('assigned_to_me', 'true');
    setFailed(false);
    setResult(undefined);
    apiFetch('/api/editorial?' + params, { signal: controller.signal })
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then((page: InboxPage) => {
        if (!Array.isArray(page.items)) throw Error();
        if (!controller.signal.aborted) setResult(page);
      })
      .catch(() => {
        if (!controller.signal.aborted) setFailed(true);
      });
    return () => controller.abort();
  }, [state, mine, cursor, reload]);
  const items = result?.items;
  const next = result?.next_cursor;
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className={pageTitleClass}>{t('editorial.inbox')}</h1>
        <Link href="/content" className={btnSecondary}>
          <ArrowLeft size={16} className="rtl:rotate-180" aria-hidden />
          {t('content.title')}
        </Link>
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <label className="flex flex-wrap items-center gap-2 text-sm">
          {t('content.colStatus')}
          <select
            className={inputClass + ' sm:w-auto'}
            value={state}
            onChange={(e) => {
              setState(e.target.value);
              setCursors([]);
            }}
          >
            <option value="">{t('media.filterAll')}</option>
            {inboxStates.map((s) => (
              <option key={s} value={s}>
                {t(`editorial.${s}`)}
              </option>
            ))}
          </select>
        </label>
        <label className="flex cursor-pointer items-center gap-2 py-2 text-sm">
          <input
            type="checkbox"
            className="size-4 accent-primary"
            checked={mine}
            onChange={(e) => {
              setMine(e.target.checked);
              setCursors([]);
            }}
          />
          {t('editorial.mine')}
        </label>
        <button
          type="button"
          className={btnSecondary + ' sm:ms-auto'}
          onClick={() => {
            setCursors([]);
            setReload((n) => n + 1);
          }}
        >
          {t('dashboard.refresh')}
        </button>
      </div>
      <div className={cardClass + ' divide-y divide-border'}>
        {items?.map((r) => (
          <Link
            key={r.id}
            href={`/content/work?type=${encodeURIComponent(r.type)}&slug=${encodeURIComponent(r.slug)}`}
            className="flex flex-wrap items-center gap-3 p-4 hover:bg-primary/5 sm:px-6"
          >
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
              <NotebookPen size={18} aria-hidden />
            </span>
            <div className="min-w-0 basis-44 flex-1">
              <strong className="block truncate">{String(r.title)}</strong>
              <span className="block break-all text-sm text-muted">
                {r.type} / {r.slug} · #{r.number}
              </span>
            </div>
            {r.assignee === account.id && <span className="text-xs">{t('editorial.mine')}</span>}
            {r.publish_at && new Date(r.publish_at).toLocaleString(locale)}{' '}
            <Status state={r.state} />
          </Link>
        ))}
        {!items?.length && (
          <p className="flex flex-col items-center gap-3 px-6 py-16 text-center text-muted">
            <span className="flex h-16 w-16 items-center justify-center rounded-2xl bg-primary/10 text-primary">
              <InboxIcon aria-hidden size={30} />
            </span>
            {failed
              ? t('contentForm.loadError')
              : items
                ? t('editorial.empty')
                : t('common.loading')}
          </p>
        )}
      </div>
      {(cursors.length > 0 || next) && (
        <nav aria-label={t('editorial.inbox')} className="flex items-center justify-between gap-2">
          <button
            type="button"
            className={btnSecondary}
            disabled={!cursors.length}
            onClick={() => setCursors(cursors.slice(0, -1))}
          >
            {t('common.previous')}
          </button>
          <span className="text-sm tabular-nums text-muted" aria-live="polite">
            {(cursors.length + 1).toLocaleString(locale)}
          </span>
          <button
            type="button"
            className={btnSecondary}
            disabled={!next}
            onClick={() => next && setCursors([...cursors, next])}
          >
            {t('common.next')}
          </button>
        </nav>
      )}
    </div>
  );
}

function sourceText(value: unknown) {
  return typeof value === 'string'
    ? value.replace(/<[^>]+>/g, ' ')
    : (JSON.stringify(value, (key, item) => (key === '_block_id' ? undefined : item), 2) ?? '—');
}

function Work({ kind, slug }: { kind: string; slug: string }) {
  const search = useSearchParams();
  const [launchVisual, setLaunchVisual] = useState(search.get('visual') === '1');
  const [published, setPublished] = useState(0);
  const { can, account, canVisit } = useAccess();
  const { t, locale } = useI18n();
  const { schema, error: schemaError } = useContentType(kind);
  const [opening, setOpening] = useState<Workspace>();
  const path = `/api/editorial/${encodeURIComponent(kind)}/${encodeURIComponent(slug)}`;
  const key = 'editorial:' + account.id + path;
  const [view, setView] = useState<Workspace>();
  const [history, setHistory] = useState('');
  const [note, setNote] = useState('');
  const [when, setWhen] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [numberChecks, setNumberChecks] = useState<NumberCheck[]>();
  const inFlight = useRef(false);
  const editor = can('content:publish');
  const translate = can('translations:write');
  const row = view?.revision;
  const source = row || view?.live;
  const state = row?.state;
  const locked = !!history || !!(state && !['editing', 'changes'].includes(state));
  const stale = !!(row && view && row.base_version !== view.base_version);
  const canWrite = (code: string) =>
    !!view &&
    !locked &&
    !stale &&
    (code ? translate && !!view.languages[code] && !staleTranslation(view, code) : view.can_edit);
  const editingFields = (schema?.fields ?? [])
    .filter((f) => !f.shared && translatableTypes.includes(f.type))
    .map((f) => ({ ...f, required: false }));

  const recovery = useEditorialRecovery(key, view, editingFields, canWrite, () => setError(''));
  const { draft, lang, dirty, local, review, edit, populate, comparison } = recovery;
  const translated = row?.translations[lang] || view?.languages[lang];
  const allowed = !local && canWrite(lang);

  // Consume the shortcut once so switching versions or languages stays in the form.
  useEffect(() => {
    if (view && schema) setLaunchVisual(false);
  }, [view, schema]);

  async function fetchWorkspace(selected = '', signal?: AbortSignal): Promise<Workspace> {
    const response = await apiFetch(
      path + (selected ? '?revision=' + encodeURIComponent(selected) : ''),
      { cache: 'no-store', signal }
    );
    if (!response.ok)
      throw Error((await parseApiErrorResponse(response, t('editorial.failed'))).message);
    return response.json();
  }

  async function load(selected = '', code = lang, stamp = recovery.stamp(), expected?: Summary) {
    const data = await fetchWorkspace(selected);
    if (expected && (data.latest?.id !== expected.id || data.latest?.lock !== expected.lock))
      throw Error(t('content.versionConflict'));
    setView(data);
    setHistory(selected);
    populate(data, Object.hasOwn(data.languages, code) ? code : '', stamp);
    return data;
  }

  // Fetch both resources concurrently. Never initialise an editable translation
  // from the generic fallback schema or repopulate after an interface language change.
  useEffect(() => {
    const controller = new AbortController();
    fetchWorkspace('', controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setOpening(data);
      })
      .catch((e) => {
        if (!controller.signal.aborted) setError(e.message);
      });
    return () => controller.abort();
  }, [path]);

  useEffect(() => {
    if (!schema || schemaError || !opening || view) return;
    const code = search.get('translation') || '';
    setView(opening);
    populate(opening, Object.hasOwn(opening.languages, code) ? code : '');
    recovery.checkLocal();
    setOpening(undefined);
  }, [schema, schemaError, opening, view]);

  async function run(action: string, extra: Record<string, unknown> = {}) {
    if (!view || inFlight.current) return;
    if (action === 'save' && !allowed) return;
    const stamp = recovery.stamp();
    inFlight.current = true;
    setBusy(true);
    setError('');
    try {
      const base = action === 'save' && recovery.saveBase();
      const body = {
        action,
        base_version: base ? base.version : view.base_version,
        expected_id: base ? base.id : (view.latest?.id ?? null),
        expected_lock: base ? base.lock : (view.latest?.lock ?? null),
        ...extra,
      };
      if (action === 'save')
        Object.assign(
          body,
          draft,
          lang
            ? {
                locale: lang,
                translation_id: base ? base.translation_id : translated?.id,
                translation_version: base ? base.translation_version : translated?.version,
              }
            : {}
        );
      const response = await apiFetch(path, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      if (response.status === 422 && action === 'submit') {
        const detail = (
          await response
            .clone()
            .json()
            .catch(() => null)
        )?.detail;
        if (detail?.code === 'review_numbers' && detail.checks?.length) {
          setNumberChecks(detail.checks);
          return;
        }
      }
      if (response.status === 409 && action === 'save' && recovery.saveBase()) {
        recovery.conflict(await load());
        return;
      }
      if (!response.ok) {
        const failure = await parseApiErrorResponse(response, t('editorial.failed'));
        throw Error(
          failure.code === 'number_review_expired'
            ? numberReviewLabels[locale].expired
            : failure.message
        );
      }
      const done: Summary = await response.json();
      const current = await load('', action === 'save' ? lang : '', stamp, done);
      if (action === 'publish') {
        announceTranslationChange();
        setPublished(current.base_version);
      }
      if (action === 'save') recovery.acknowledge(current, stamp);
      if (action !== 'save') setNote('');
    } catch (e) {
      setError(e instanceof Error ? e.message : t('editorial.failed'));
    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  }

  useEffect(() => {
    if (!dirty || busy || error || !allowed || review) return;
    const timer = setTimeout(() => void run('save'), 1200);
    return () => clearTimeout(timer);
  }, [draft, dirty, busy, error, allowed, review]);

  if (!view && (schemaError || error))
    return (
      <div className={alertError} role="alert">
        {schemaError || error}
        <button type="button" className={btnSecondary} onClick={() => window.location.reload()}>
          {t('dashboard.refresh')}
        </button>
      </div>
    );
  if (!view || !schema || !source)
    return <div className={error ? alertError : ''}>{error || t('common.loading')}</div>;
  const cannot = busy || dirty;
  const canSubmit = view.can_edit || row?.author === account.id;
  const independent = view.require_independent_review;
  const copy = approvalCopy[locale];
  const blocked = !!(independent && !view.can_approve);
  const invalidReview = !!(independent && view.review_valid === false);
  function guidance() {
    if (invalidReview) return copy.expired;
    if (row && !view?.people.length) return copy.missing;
    if (state === 'review') return blocked ? copy.pending : copy.check;
    if (state === 'approved' || state === 'scheduled') {
      const reviewer = view?.people.find((person) => person.id === row?.reviewer);
      return [t('editorial.approved'), reviewer?.name].filter(Boolean).join(' · ');
    }
    return copy.guide;
  }
  const canRelease =
    editor && (!Object.keys(row?.translations || {}).length || can('translations:publish'));
  const compare = translated?.source;
  const differs = (a: Draft['fields'], b: Draft['fields'], key: string) =>
    !schema.fields.some((f) => f.name === key && f.shared) && !sameSourceField(key, a[key], b[key]);
  const changed = compare
    ? Array.from(new Set([...Object.keys(compare), ...Object.keys(source.fields)])).filter((n) =>
        differs(compare, source.fields, n)
      )
    : [];
  const waiting = Object.entries(row?.translations || {})
    .filter(([, part]) =>
      Object.keys({ ...part.source, ...source.fields }).some((key) =>
        differs(part.source ?? {}, source.fields, key)
      )
    )
    .map(([code]) => code);
  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link className={btnSecondary} href="/content/work">
          <ArrowLeft size={15} aria-hidden className="rtl:rotate-180" />
          {t('editorial.inbox')}
        </Link>
        <span role="status" className="text-sm text-muted">
          {busy ? (
            t('common.saving')
          ) : dirty ? (
            t('editorial.pending')
          ) : row && !history ? (
            <>
              <Check size={14} className="inline" /> {t('editorial.saved')} · #{row.number}
            </>
          ) : null}
        </span>
      </div>
      <header className="space-y-1 break-words">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className={pageTitleClass}>{t('editorial.work')}</h1>
          {row && <Status state={row.state} />}
        </div>
        <p className="text-sm text-muted">
          {kind} / {slug} · {t('editorial.source')} v{view.base_version}
        </p>
      </header>
      {numberChecks && (
        <NumberReview
          checks={numberChecks}
          languages={view.languages}
          onCancel={() => setNumberChecks(undefined)}
          onEdit={(code) => {
            setNumberChecks(undefined);
            populate(view, code);
          }}
          onSubmit={(ids) => {
            setNumberChecks(undefined);
            void run('submit', { number_confirmations: ids });
          }}
        />
      )}
      {!!published && canVisit('/translations') && !history && (
        <TranslationAlert key={published} publishedId={view.content_id} />
      )}
      {error && (
        <div role="alert" className={alertError}>
          {error}
        </div>
      )}
      {(stale || staleTranslation(view, local?.copy.lang || lang)) && !history && (
        <div className={alertWarning}>{t('content.versionConflict')}</div>
      )}
      {local && comparison && !history && (
        <EditorialRecovery
          key={JSON.stringify([local.key, view.latest?.id, view.latest?.lock])}
          copy={local.copy}
          current={comparison}
          disabled={busy || !canWrite(local.copy.lang)}
          onRecover={recovery.recover}
          onDiscard={recovery.discard}
        />
      )}
      {dirty && review && <p className={alertWarning}>{t('editorial.reviewLocal')}</p>}
      <div className={editorGrid}>
        <section className={editorPanel}>
          <div className="flex flex-wrap gap-2 border-b border-border pb-4">
            {['', ...Object.keys(view.languages)].map((code) => (
              <button
                key={code}
                className={lang === code ? btnPrimary : btnSecondary}
                aria-pressed={lang === code}
                disabled={cannot}
                onClick={() => populate(view, code)}
              >
                {code ? view.languages[code].name : t('editorial.source')}
                {code && row?.translations[code] ? ' ✓' : ''}
              </button>
            ))}
          </div>
          {lang && (
            <div className="rounded-lg bg-primary/5 p-3 text-sm">
              <strong>{t(changed.length ? 'editorial.stale' : 'editorial.source')}</strong>
              {row?.translations[lang]
                ? ' #' + row.translations[lang].source_revision
                : view.languages[lang]?.source_version
                  ? ' v' + view.languages[lang].source_version
                  : ''}
              {editingFields.map((f) => (
                <details key={f.name} open={changed.includes(f.name)} className="mt-2">
                  <summary className="cursor-pointer">{f.label}</summary>
                  {changed.includes(f.name) && (
                    <del className="block whitespace-pre-wrap break-all text-danger">
                      {sourceText(compare?.[f.name])}
                    </del>
                  )}
                  <p className="whitespace-pre-wrap break-words">
                    {sourceText(source.fields[f.name])}
                  </p>
                </details>
              ))}
            </div>
          )}
          <Discussions
            key={view.content_id + '-' + lang}
            contentId={view.content_id}
            version={row?.base_version ?? view.base_version}
            revision={row?.id}
            language={lang}
            dirty={!!dirty || !!local || busy}
          >
            <fieldset disabled={!allowed} className="min-w-0 space-y-5">
              <ContentReadOnly.Provider value={!allowed}>
                <ContentFields
                  page={schema.name === 'page'}
                  startVisual={launchVisual && !lang && !history}
                  language={lang || undefined}
                  onApplyPage={(changes) =>
                    allowed && edit({ ...draft, fields: { ...draft.fields, ...changes } })
                  }
                  key={lang + history}
                  fields={lang ? editingFields : schema.fields}
                  values={draft.fields}
                  translation={!!lang}
                  original={lang ? source.fields : undefined}
                  onChange={(name, value) =>
                    allowed && edit({ ...draft, fields: { ...draft.fields, [name]: value } })
                  }
                />
              </ContentReadOnly.Provider>
              {!lang &&
                (['title', 'description'] as const).map((k) => (
                  <label key={k} className={labelClass}>
                    {t(k === 'title' ? 'contentForm.metaTitle' : 'contentForm.metaDescription')}
                    <input
                      className={inputClass}
                      value={String(draft.meta[k] ?? '')}
                      onChange={(e) =>
                        edit({ ...draft, meta: { ...draft.meta, [k]: e.target.value } })
                      }
                    />
                  </label>
                ))}
            </fieldset>
          </Discussions>
          {allowed && (
            <button className={btnPrimary} disabled={busy} onClick={() => run('save')}>
              <Save size={16} aria-hidden />
              {lang ? t('editorial.confirm') : t('common.save')}
            </button>
          )}
        </section>
        <aside className="min-w-0 space-y-4 break-words">
          <section className={cardClass + ' space-y-4 p-4 sm:p-5'}>
            {row && (
              <div className="flex flex-wrap items-center justify-between gap-2">
                <strong>#{row.number}</strong>
                {can('content:preview') && (
                  <EditionPreview
                    key={[row.id, row.lock, lang].join('-')}
                    kind={kind}
                    slug={slug}
                    language={lang}
                    endpoint={path + '/' + row.id + '/preview'}
                    disabled={cannot}
                    published={view.live_published}
                    live={view.live}
                    draft={row}
                    currentTranslation={
                      view.languages[lang]?.published ? view.languages[lang] : undefined
                    }
                    draftTranslation={row.translations[lang]}
                    fields={schema.fields}
                  />
                )}
              </div>
            )}
            {waiting.length > 0 && (
              <p className={alertWarning}>
                {t('editorial.stale')} · {waiting.join(', ')}
              </p>
            )}
            {independent && !history && (
              <div
                className="space-y-1 rounded-lg bg-primary/5 p-3 text-sm"
                data-testid="editorial-independent-review"
              >
                <strong>{copy.name}</strong>
                <p>{guidance()}</p>
              </div>
            )}
            {row?.note && (
              <blockquote className="whitespace-pre-wrap border-s-2 border-primary ps-3 text-sm">
                {row.note}
              </blockquote>
            )}
            {row && !history && (
              <>
                <label className={labelClass}>
                  {t('editorial.reviewer')}
                  <select
                    className={inputClass}
                    value={row.assignee || ''}
                    disabled={
                      cannot || !canSubmit || !['editing', 'changes', 'review'].includes(row.state)
                    }
                    onChange={(e) => run('assign', { assignee: e.target.value || null })}
                  >
                    <option value="">—</option>
                    {view.people.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                  </select>
                </label>
                <fieldset disabled={cannot} className="flex min-w-0 flex-col gap-3">
                  {canSubmit && !locked && (
                    <button
                      className={btnPrimary}
                      disabled={!!waiting.length || stale}
                      onClick={() => run('submit')}
                    >
                      <Send size={15} />
                      {t('editorial.submit')}
                    </button>
                  )}
                  {row.state === 'review' &&
                    editor &&
                    (!row.assignee || row.assignee === account.id) && (
                      <>
                        <label className={labelClass}>
                          {t('editorial.note')}
                          <textarea
                            className={inputClass}
                            value={note}
                            maxLength={2000}
                            onChange={(e) => setNote(e.target.value)}
                          />
                        </label>
                        <button
                          className={btnPrimary}
                          data-testid="editorial-approve"
                          disabled={blocked}
                          onClick={() => run('approve', { note })}
                        >
                          {t('editorial.approve')}
                        </button>
                        <button
                          className={btnSecondary}
                          onClick={() => run('request_changes', { note })}
                        >
                          {t('editorial.return')}
                        </button>
                      </>
                    )}
                  {row.state === 'approved' && canRelease && !invalidReview && (
                    <>
                      <button
                        className={btnPrimary}
                        data-testid="editorial-publish"
                        onClick={() => run('publish')}
                      >
                        {t('content.publish')}
                      </button>
                      <input
                        aria-label={t('editorial.schedule')}
                        type="datetime-local"
                        className={inputClass}
                        value={when}
                        onChange={(e) => setWhen(e.target.value)}
                      />
                      <button
                        disabled={!when}
                        className={btnSecondary}
                        onClick={() =>
                          run('schedule', { publish_at: new Date(when).toISOString() })
                        }
                      >
                        <Clock size={16} />
                        {t('editorial.schedule')}
                      </button>
                    </>
                  )}
                  {row.publish_at && <time>{new Date(row.publish_at).toLocaleString(locale)}</time>}
                  {row.state === 'scheduled' && editor && (
                    <button className={btnSecondary} onClick={() => run('cancel')}>
                      {t('editorial.cancel')}
                    </button>
                  )}
                  {((row.state === 'approved' && editor) ||
                    (row.state === 'review' && canSubmit)) && (
                    <button className={btnSecondary} onClick={() => run('reopen')}>
                      {t('editorial.reopen')}
                    </button>
                  )}
                  {row.state !== 'scheduled' && (editor || (!locked && view.can_edit)) && (
                    <button
                      className="text-sm text-danger"
                      onClick={() => confirm(t('editorial.discard') + '?') && run('discard')}
                    >
                      {t('editorial.discard')}
                    </button>
                  )}
                </fieldset>
              </>
            )}
            {history && row && (
              <>
                <button
                  className={btnSecondary}
                  onClick={() => load('', '').catch((e) => setError(e.message))}
                >
                  {t('editorial.work')}
                </button>
                {view.can_edit && (
                  <button
                    className={btnPrimary}
                    disabled={cannot}
                    onClick={() => run('restore', { revision: row.id })}
                  >
                    {t('editorial.restore')}
                  </button>
                )}
              </>
            )}
            {!row && !history && view.latest?.published_version === view.base_version && editor && (
              <button
                className={btnSecondary}
                disabled={cannot}
                onClick={() => run('undo', { revision: view.latest?.id })}
              >
                {t('editorial.undo')}
              </button>
            )}
            {!row && !history && (
              <p className="text-sm text-muted">
                {t('editorial.source')} · {String(view.live.fields.title ?? slug)}
              </p>
            )}
          </section>
          {!!view.history.length && (
            <section className={cardClass + ' p-4'}>
              <h2 className="mb-3 flex items-center gap-2 font-semibold">
                <History size={16} />
                {t('editorial.history')}
              </h2>
              <div className="max-h-72 overflow-y-auto">
                {view.history.map((r) => (
                  <button
                    key={r.id}
                    disabled={cannot}
                    className="flex w-full flex-wrap items-center justify-between gap-2 rounded-lg p-2 text-sm hover:bg-primary/5"
                    onClick={() => load(r.id).catch((e) => setError(e.message))}
                  >
                    #{r.number} <Status state={r.state} />
                  </button>
                ))}
              </div>
            </section>
          )}
        </aside>
      </div>
    </div>
  );
}
export default function EditorialPage() {
  const search = useSearchParams();
  const slug = search.get('slug');
  const kind = search.get('type') || 'post';
  return slug ? <Work key={kind + '/' + slug} kind={kind} slug={slug} /> : <Inbox />;
}

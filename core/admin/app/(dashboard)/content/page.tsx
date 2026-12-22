'use client';

import { useEffect, useState, useRef } from 'react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import {
  ArrowUpFromLine,
  Clock3,
  Eye,
  EyeOff,
  FileText,
  Files,
  Inbox,
  LayoutTemplate,
  LoaderCircle,
  PanelsTopLeft,
  NotebookPen,
  Network,
  Pencil,
  Plus,
  SlidersHorizontal,
  Trash2,
} from 'lucide-react';
import {
  PageSearch,
  Pager,
  NoResults,
  libraryTab,
  selectedTab,
  idleTab,
  totalLabel,
} from '@/components/LibraryControls';
import { apiFetch } from '@/lib/api';
import { catalogWarning } from '@/components/forms/catalogImpact';
import { useAccess } from '@/lib/access';
import { parseApiErrorResponse } from '@/lib/apiError';
import { useContentTypes } from '@/lib/contentTypes';
import { isFutureUnpublishTime, isScheduledForPublication } from '@/lib/scheduling';
import { useI18n } from '@/lib/i18n';
import { visualLabels } from '@/components/visual/labels';
import { labels as checkLabels } from '@/components/site-audit/labels';
import { map as dependencyMap, ScanStatus, type Impact } from '@/components/site-audit/shared';
import { readReport, type Scan } from '@/components/site-audit/report';
import TranslationAlert from '@/components/translation-center/TranslationAlert';
import { announceTranslationChange } from '@/lib/translationUpdates';
import {
  alertError,
  alertWarning,
  badgeAccent,
  badgeSuccess,
  badgeWarning,
  btnPrimary,
  btnSecondary,
  inputSmClass,
  cardClass,
  pageDescriptionClass,
  pageTitleClass,
  thClass,
} from '@/components/ui';

const rowAction =
  'inline-flex shrink-0 items-center justify-center rounded-lg p-2.5 text-muted transition-colors focus-visible:ring-2 focus-visible:ring-ring hover:bg-primary/10 hover:text-primary';

interface Content {
  created_by: string;
  id: string;
  slug: string;
  version: number;
  status: 'draft' | 'published';
  title: string;
  publish_at: string | null;
  unpublish_at: string | null;
  updated_at: string;
}

interface ContentListResponse {
  items: Content[];
  total: number;
  page: number;
  limit: number;
  pages: number;
}

export default function ContentPage() {
  const { t, locale } = useI18n();
  const { can, canCreate, canEdit, canVisit } = useAccess();
  const searchParams = useSearchParams();
  const typeParam = searchParams.get('type');
  const { contentTypes, error: contentTypesError } = useContentTypes();
  const [content, setContent] = useState<Content[]>([]);
  const [checkingId, setCheckingId] = useState<string>();
  const [preflight, setPreflight] = useState<{ entry: Content; scan?: Scan }>();
  const deleteCheck = useRef<AbortController | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [fallbackType, setFallbackType] = useState('post');
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const contentType = typeParam || fallbackType;
  const [query, setQuery] = useState('');
  const [term, setTerm] = useState('');
  const [status, setStatus] = useState('');
  const [total, setTotal] = useState<number | null>(null);
  const requestId = useRef(0);
  const pending = useRef<AbortController | null>(null);
  const filter = can('content:read') ? status : '';
  const search = query.trim();

  function dismissCheck() {
    deleteCheck.current?.abort();
    deleteCheck.current = null;
    setCheckingId(undefined);
    setPreflight(undefined);
  }

  useEffect(() => {
    if (term === search) return;
    const timer = setTimeout(
      () => {
        setTerm(search);
        setPage(1);
      },
      search ? 300 : 0
    );
    return () => clearTimeout(timer);
  }, [term, search]);

  const fetchContent = async () => {
    const id = ++requestId.current;
    dismissCheck();
    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    setLoading(true);
    setError(null);

    try {
      const params = new URLSearchParams({ page: String(page), limit: '10' });
      if (filter) params.set('status', filter);
      if (term) params.set('q', term);
      const response = await apiFetch(
        `/api/editor-content/${encodeURIComponent(contentType)}?${params}`,
        { signal: controller.signal, cache: 'no-store' }
      );

      if (!response.ok) {
        throw new Error(t('content.fetchError'));
      }

      const data: ContentListResponse = await response.json();
      if (id !== requestId.current) return;
      if (page > Math.max(1, data.pages)) {
        setPage(Math.max(1, data.pages));
        return;
      }
      setTotal(data.total);
      setContent(data.items);
      setTotalPages(data.pages);
    } catch (err) {
      if (id !== requestId.current) return;
      setContent([]);
      setTotal(null);
      setTotalPages(1);
      setError(err instanceof Error ? err.message : t('content.loadError'));
    } finally {
      if (id === requestId.current) setLoading(false);
    }
  };

  useEffect(() => {
    if (typeParam || contentTypes.length === 0) return;
    if (contentTypes.some((type) => type.name === fallbackType)) return;
    setFallbackType(contentTypes[0].name);
  }, [contentTypes, fallbackType, typeParam]);

  useEffect(() => {
    fetchContent();
    return () => {
      requestId.current++;
      pending.current?.abort();
      deleteCheck.current?.abort();
    };
  }, [contentType, page, filter, term]);

  const handleAction = async (item: Content, action: 'publish' | 'unpublish' | 'delete') => {
    const origin = requestId.current;
    const deleting = action === 'delete';
    let message = deleting ? t('content.confirmDelete') : '';
    if (deleting) {
      if (canVisit('/dependencies')) {
        const l = checkLabels[locale];
        dismissCheck();
        const controller = new AbortController();
        deleteCheck.current = controller;
        setCheckingId(item.id);
        let waited = false;
        try {
          const { result, scan } = await readReport<Impact>(
            '/impact/' + encodeURIComponent(item.id) + '?limit=6',
            controller.signal,
            false,
            ({ scan }) => {
              waited = true;
              if (!controller.signal.aborted) setPreflight({ entry: item, scan });
            }
          );
          if (controller.signal.aborted || origin !== requestId.current) return;
          // A background run can finish minutes later. Never reopen a destructive
          // confirmation automatically or base it on the prior report.
          if (waited || scan?.state !== 'ready' || !result) {
            setPreflight({ entry: item, scan });
            return;
          }
          if (result.root.id !== item.id || result.root.slug !== item.slug) throw Error();
          const { affected, affected_total = affected.length } = result;
          if (affected_total) {
            const entries = affected.slice(0, 6).map((entry) => '• ' + entry.title.slice(0, 74));
            message +=
              '\n\n' +
              l.affected +
              ' · ' +
              affected_total.toLocaleString(locale) +
              '\n' +
              entries.join('\n');
            if (entries.length < affected_total) message += '\n…';
          }
        } catch {
          if (!controller.signal.aborted) setPreflight({ entry: item });
          return;
        } finally {
          if (!controller.signal.aborted) setCheckingId(undefined);
        }
      }
    }
    if (
      action !== 'publish' &&
      item.status === 'published' &&
      ['service', 'specialist'].includes(contentType)
    ) {
      const warning = await catalogWarning(item.id, locale);
      if (warning) message = [message, warning].filter(Boolean).join('\n\n');
    }
    if (origin !== requestId.current || (message && !confirm(message))) return;

    try {
      const path = `/api/content/${encodeURIComponent(contentType)}/${encodeURIComponent(item.slug)}`;
      const response = await apiFetch(
        `${path}${deleting ? '' : '/' + action}?expected_version=${item.version}`,
        { method: deleting ? 'DELETE' : 'POST' }
      );

      if (origin !== requestId.current) return;
      if (!response.ok) {
        const problem = await parseApiErrorResponse(response, t(`content.${action}Error`));
        if (response.status === 409 && problem.code === 'version_conflict') {
          // Keep the current type and pagination. Review the refreshed item
          // before explicitly repeating the action on its new version.
          await fetchContent();
          setError(t('content.versionConflict'));
          return;
        }
        throw new Error(problem.message);
      }

      announceTranslationChange();
      fetchContent();
    } catch (err) {
      alert(err instanceof Error ? err.message : t(`content.${action}Failed`));
    }
  };

  const currentTypeLabel =
    contentTypes.find((type) => type.name === contentType)?.label ?? contentType;
  const typeOptions =
    contentTypes.length > 0 ? contentTypes : [{ name: contentType, label: currentTypeLabel }];
  const editPath = (slug: string) =>
    `/content/edit?type=${encodeURIComponent(contentType)}&slug=${encodeURIComponent(slug)}`;

  const EntryIcon = contentType === 'page' ? LayoutTemplate : FileText;
  const hasCanvas =
    contentType === 'page' &&
    contentTypes
      .find((type) => type.name === 'page')
      ?.fields?.some((field) => field.name === 'blocks' && field.type === 'blocks');

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className={pageTitleClass}>{t('content.title')}</h1>
            {!loading && term === search && total !== null && (
              <span className={totalLabel}>{total.toLocaleString(locale)}</span>
            )}
          </div>
          <p className={pageDescriptionClass}>{t('content.subtitle')}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {(canCreate || can('translations:write')) && (
            <Link className={btnSecondary} href="/content/work" title={t('editorial.inbox')}>
              <Inbox size={17} aria-hidden />{' '}
              <span className="sr-only sm:not-sr-only">{t('editorial.inbox')}</span>
            </Link>
          )}
          {canCreate && (
            <Link
              href={`/content/new?type=${encodeURIComponent(contentType)}`}
              className={btnPrimary}
            >
              <Plus size={17} aria-hidden /> {t('content.newWithType', { type: currentTypeLabel })}
            </Link>
          )}
        </div>
      </div>

      {canVisit('/translations') && <TranslationAlert key={contentType} />}
      {contentTypesError && <div className={alertWarning}>{contentTypesError}</div>}
      {error && (
        <div role="alert" className={alertError}>
          {error}
        </div>
      )}
      {preflight && (
        <aside
          className={cardClass + ' sticky top-20 z-10 space-y-3 p-4'}
          data-testid="delete-check"
        >
          <div className="flex flex-wrap items-center gap-2">
            <bdi className="min-w-0 flex-1 truncate font-semibold">
              {preflight.entry.title || preflight.entry.slug}
            </bdi>
            <Link
              className="text-sm font-semibold text-primary hover:underline"
              href={dependencyMap(preflight.entry.id)}
            >
              {t('nav.dependencies')}
            </Link>
            <button type="button" className={btnSecondary} onClick={dismissCheck}>
              {t(checkingId ? 'common.cancel' : 'common.close')}
            </button>
          </div>
          {preflight.scan ? (
            <ScanStatus scan={preflight.scan} deleting />
          ) : (
            <p className={alertError} role="alert">
              {checkLabels[locale].unknown}
            </p>
          )}
        </aside>
      )}
      <div className={`${cardClass} overflow-hidden`}>
        <div className="flex flex-wrap items-center justify-between gap-x-5 gap-y-2 border-b border-border px-4 sm:px-6">
          <div
            role="group"
            aria-label={t('content.typeFilter')}
            className="flex min-w-0 flex-wrap gap-x-5"
          >
            {typeOptions.map((type) => {
              const Icon =
                type.name === 'page' ? LayoutTemplate : type.name === 'post' ? FileText : Files;
              return (
                <Link
                  key={type.name}
                  href={`/content?type=${encodeURIComponent(type.name)}`}
                  scroll={false}
                  onClick={() => setPage(1)}
                  aria-current={contentType === type.name ? 'page' : undefined}
                  className={`${libraryTab} ${contentType === type.name ? selectedTab : idleTab}`}
                >
                  <Icon size={16} aria-hidden />
                  <span className="min-w-0 break-words">{type.label}</span>
                </Link>
              );
            })}
          </div>
          <div className="mb-3 flex w-full min-w-0 flex-wrap items-center gap-2 sm:my-3 sm:w-auto sm:flex-1 sm:justify-end">
            <PageSearch
              query={query}
              label={checkLabels[locale].search}
              onChange={(value) => setQuery(value.slice(0, 255))}
            />
            {can('content:read') && (
              <label className="relative w-full max-w-full sm:w-auto">
                <SlidersHorizontal
                  aria-hidden
                  size={15}
                  className="pointer-events-none absolute start-3 top-1/2 -translate-y-1/2 text-muted"
                />
                <select
                  aria-label={t('content.colStatus')}
                  value={filter}
                  onChange={(event) => {
                    setStatus(event.target.value);
                    setPage(1);
                  }}
                  className={`${inputSmClass} !ps-9 !pe-6`}
                >
                  <option value="">
                    {t('content.colStatus')} · {t('media.filterAll')}
                  </option>
                  <option value="draft">{t('common.draft')}</option>
                  <option value="published">{t('common.published')}</option>
                </select>
              </label>
            )}
          </div>
        </div>

        {loading || term !== search ? (
          <div className="py-14 text-center text-sm text-muted" role="status">
            {t('common.loading')}
          </div>
        ) : !content.length && (term || filter) && !error ? (
          <NoResults label={checkLabels[locale].noResults} />
        ) : !content.length && !error ? (
          <div className="flex flex-col items-center gap-3 px-6 py-16 text-center">
            <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-primary/10 text-primary">
              <EntryIcon aria-hidden size={30} strokeWidth={1.6} />
            </div>
            <p className="font-medium">{t('content.empty')}</p>
            {canCreate && (
              <Link
                href={`/content/new?type=${encodeURIComponent(contentType)}`}
                className="text-sm text-primary hover:underline"
              >
                {t('content.emptyCta', { type: currentTypeLabel })}
              </Link>
            )}
          </div>
        ) : !content.length ? null : (
          <table className="block w-full text-start md:table md:table-fixed">
            <thead className="sr-only md:not-sr-only md:table-header-group">
              <tr className="border-b border-border bg-surface-muted/50">
                <th className={`${thClass} !ps-6 !text-start`}>{t('content.colTitle')}</th>
                <th className={`${thClass} w-40 !text-start`}>{t('content.colStatus')}</th>
                <th className={`${thClass} w-36 !text-start`}>{t('content.colUpdated')}</th>
                <th className={`${thClass} w-60 !pe-6 !text-end`}>{t('content.colActions')}</th>
              </tr>
            </thead>
            <tbody className="block divide-y divide-border/70 md:table-row-group">
              {content.map((item) => {
                const scheduled = isScheduledForPublication(item.status, item.publish_at);
                const unpublishPending = isFutureUnpublishTime(item.status, item.unpublish_at);
                const scheduledDate =
                  scheduled && item.publish_at
                    ? new Date(item.publish_at).toLocaleString(locale, {
                        dateStyle: 'medium',
                        timeStyle: 'short',
                      })
                    : '';
                const published = item.status === 'published';
                const editLabel = canEdit(item) ? t('common.edit') : t('dashboard.open');
                const action = published ? 'unpublish' : 'publish';
                const actionLabel = t(`content.${action}`);
                return (
                  <tr
                    key={item.id}
                    className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-2 px-4 py-4 transition-colors hover:bg-primary/[.025] md:table-row"
                  >
                    <td className="col-span-2 min-w-0 md:py-4 md:ps-6 md:pe-3">
                      <div className="flex items-center gap-3">
                        <span className="hidden h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-primary/[.08] text-primary xl:flex">
                          <EntryIcon aria-hidden size={19} strokeWidth={1.7} />
                        </span>
                        <div className="min-w-0">
                          <Link
                            className="line-clamp-2 break-words text-sm font-semibold text-foreground hover:text-primary hover:underline"
                            href={editPath(item.slug)}
                            prefetch={false}
                          >
                            <bdi>{item.title.trim() || item.slug}</bdi>
                          </Link>
                          <span
                            className="mt-0.5 block truncate text-xs text-muted rtl:text-right"
                            title={item.slug}
                            dir="ltr"
                          >
                            /{item.slug}
                          </span>
                        </div>
                      </div>
                    </td>
                    <td className="min-w-0 md:px-4 md:py-3">
                      <span
                        className={
                          scheduled ? badgeAccent : published ? badgeSuccess : badgeWarning
                        }
                      >
                        {scheduled ? (
                          <Clock3 aria-hidden size={12} />
                        ) : (
                          <span aria-hidden className="h-1.5 w-1.5 rounded-full bg-current" />
                        )}
                        {scheduled
                          ? t('scheduling.scheduled')
                          : published
                            ? t('common.published')
                            : t('common.draft')}
                      </span>
                      {scheduled && (
                        <time
                          dateTime={item.publish_at ?? undefined}
                          className="mt-1 block text-xs text-muted"
                        >
                          {t('scheduling.scheduledFor', { date: scheduledDate })}
                        </time>
                      )}
                    </td>
                    <td className="text-end text-xs tabular-nums text-muted md:px-4 md:py-3 md:text-start md:text-[13px]">
                      <time
                        dateTime={item.updated_at}
                        title={new Date(item.updated_at).toLocaleString(locale)}
                      >
                        {new Date(item.updated_at).toLocaleDateString(locale, {
                          dateStyle: 'medium',
                        })}
                      </time>
                    </td>
                    <td className="col-span-2 md:py-3 md:pe-4">
                      <div className="flex flex-wrap items-center justify-end">
                        <Link
                          href={editPath(item.slug)}
                          prefetch={false}
                          className={rowAction}
                          title={editLabel}
                          aria-label={editLabel}
                        >
                          {canEdit(item) ? <Pencil size={16} /> : <Eye size={16} />}
                        </Link>
                        {hasCanvas && canEdit(item) && (
                          <Link
                            href={`/content/work?type=page&slug=${encodeURIComponent(item.slug)}&visual=1`}
                            prefetch={false}
                            className={rowAction}
                            data-testid={'visual-link-' + item.slug}
                            title={visualLabels[locale].name}
                            aria-label={visualLabels[locale].name}
                          >
                            <PanelsTopLeft size={17} />
                          </Link>
                        )}
                        {(can('translations:write') || can('content:write') || canEdit(item)) && (
                          <Link
                            href={`/content/work?type=${encodeURIComponent(contentType)}&slug=${encodeURIComponent(item.slug)}`}
                            prefetch={false}
                            className={rowAction}
                            title={t('editorial.work')}
                            aria-label={t('editorial.work')}
                          >
                            <NotebookPen size={17} />
                          </Link>
                        )}
                        {can('content:publish') && (
                          <button
                            type="button"
                            onClick={() => handleAction(item, action)}
                            aria-label={actionLabel}
                            title={
                              scheduled || unpublishPending
                                ? actionLabel + ' · ' + t('scheduling.manualHint')
                                : actionLabel
                            }
                            className={rowAction}
                          >
                            {published ? <EyeOff size={17} /> : <ArrowUpFromLine size={17} />}
                          </button>
                        )}
                        {canVisit('/dependencies') && (
                          <Link
                            href={dependencyMap(item.id)}
                            prefetch={false}
                            className={rowAction}
                            title={t('nav.dependencies')}
                            aria-label={t('nav.dependencies')}
                          >
                            <Network size={16} />
                          </Link>
                        )}
                        {can('content:delete') && (
                          <button
                            type="button"
                            onClick={() => handleAction(item, 'delete')}
                            disabled={!!checkingId}
                            aria-busy={checkingId === item.id}
                            className={`${rowAction} hover:!bg-danger/10 hover:!text-danger`}
                            title={t('common.delete')}
                            aria-label={t('common.delete')}
                          >
                            {checkingId === item.id ? (
                              <LoaderCircle
                                size={16}
                                className="animate-spin"
                                aria-label={t('common.loading')}
                              />
                            ) : (
                              <Trash2 size={16} />
                            )}
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
        {!loading && term === search && <Pager page={page} pages={totalPages} setPage={setPage} />}
      </div>
    </div>
  );
}

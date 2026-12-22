'use client';

import { Fragment, useEffect, useState } from 'react';
import { ChevronDown, ChevronRight, ScrollText } from 'lucide-react';
import { apiFetch } from '@/lib/api';
import { parseApiErrorResponse } from '@/lib/apiError';
import { useI18n } from '@/lib/i18n';
import {
  alertError,
  badgePrimary,
  btnPrimary,
  btnSecondary,
  btnSmSecondary,
  cardClass,
  inputClass,
  labelClass,
  pageDescriptionClass,
  pageTitleClass,
  spinnerClass,
  tdClass,
  thClass,
} from '@/components/ui';

const PAGE_SIZE = 20;

interface AuditLogItem {
  id: string;
  user_id: string | null;
  api_key_id: string | null;
  actor_label?: string | null;
  action: string;
  entity_type: string;
  entity_id: string;
  payload: unknown;
  ip: string | null;
  created_at: string;
}

interface AuditLogResponse {
  items: AuditLogItem[];
  total: number;
  page: number;
  limit: number;
  pages: number;
}

interface AuditLogFilters {
  action: string;
  entityType: string;
  entityId: string;
  userId: string;
}

const EMPTY_FILTERS: AuditLogFilters = {
  action: '',
  entityType: '',
  entityId: '',
  userId: '',
};

function timestamp(value: string): number {
  const time = new Date(value).getTime();
  return Number.isNaN(time) ? 0 : time;
}

function formatDateTime(value: string, locale: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '—';
  return date.toLocaleString(locale, {
    dateStyle: 'medium',
    timeStyle: 'medium',
  });
}

function isSensitiveKey(key: string): boolean {
  const compactKey = key.toLowerCase().replace(/[-_\s]/g, '');
  return ['password', 'secret', 'token', 'apikey', 'authorization', 'keyhash'].some((part) =>
    compactKey.includes(part)
  );
}

function maskSensitivePayload(value: unknown, maskedValue: string): unknown {
  if (Array.isArray(value)) {
    return value.map((item) => maskSensitivePayload(item, maskedValue));
  }

  if (value !== null && typeof value === 'object') {
    const masked: Record<string, unknown> = {};
    for (const [key, nestedValue] of Object.entries(value as Record<string, unknown>)) {
      masked[key] = isSensitiveKey(key)
        ? maskedValue
        : maskSensitivePayload(nestedValue, maskedValue);
    }
    return masked;
  }

  return value;
}

function formatPayload(payload: unknown, maskedValue: string): string {
  try {
    return JSON.stringify(maskSensitivePayload(payload, maskedValue), null, 2) ?? String(payload);
  } catch {
    return String(payload);
  }
}

export default function AuditLogPage() {
  const { t, locale } = useI18n();
  const [items, setItems] = useState<AuditLogItem[]>([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [draftFilters, setDraftFilters] = useState<AuditLogFilters>({ ...EMPTY_FILTERS });
  const [appliedFilters, setAppliedFilters] = useState<AuditLogFilters>({ ...EMPTY_FILTERS });
  const [expandedRows, setExpandedRows] = useState<Set<string>>(new Set());
  const [reloadToken, setReloadToken] = useState(0);

  useEffect(() => {
    let cancelled = false;

    const loadAuditLog = async () => {
      setLoading(true);
      setError(null);

      const params = new URLSearchParams({
        page: String(page),
        limit: String(PAGE_SIZE),
      });
      if (appliedFilters.action.trim()) params.set('action', appliedFilters.action.trim());
      if (appliedFilters.entityType.trim()) {
        params.set('entity_type', appliedFilters.entityType.trim());
      }
      if (appliedFilters.entityId.trim()) params.set('entity_id', appliedFilters.entityId.trim());
      if (appliedFilters.userId.trim()) params.set('user_id', appliedFilters.userId.trim());

      try {
        const response = await apiFetch(`/api/audit-log?${params.toString()}`);
        if (!response.ok) {
          const parsed = await parseApiErrorResponse(response, t('auditLog.error'));
          throw new Error(parsed.message);
        }

        const data: AuditLogResponse = await response.json();
        if (cancelled) return;

        const sortedItems = (Array.isArray(data.items) ? data.items : [])
          .slice()
          .sort((a, b) => timestamp(b.created_at) - timestamp(a.created_at));
        setItems(sortedItems);
        setTotalPages(Math.max(1, typeof data.pages === 'number' ? data.pages : 1));
        setExpandedRows(new Set());
      } catch (err) {
        if (cancelled) return;
        setItems([]);
        setTotalPages(1);
        setError(err instanceof Error && err.message ? err.message : t('auditLog.error'));
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    loadAuditLog();
    return () => {
      cancelled = true;
    };
  }, [page, appliedFilters, reloadToken]);

  const updateDraftFilter = (field: keyof AuditLogFilters, value: string) => {
    setDraftFilters((current) => ({ ...current, [field]: value }));
  };

  const applyFilters = (event: React.FormEvent) => {
    event.preventDefault();
    setAppliedFilters({ ...draftFilters });
    setPage(1);
  };

  const resetFilters = () => {
    setDraftFilters({ ...EMPTY_FILTERS });
    setAppliedFilters({ ...EMPTY_FILTERS });
    setPage(1);
  };

  const togglePayload = (id: string) => {
    setExpandedRows((current) => {
      const next = new Set(current);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  };

  const actorFor = (item: AuditLogItem): string => {
    if (item.actor_label) return item.actor_label;
    if (item.user_id) return item.user_id;
    return item.api_key_id ? t('auditLog.machine') : t('auditLog.system');
  };

  return (
    <div>
      <div className="mb-8">
        <h1 className={pageTitleClass}>{t('auditLog.title')}</h1>
        <p className={pageDescriptionClass}>{t('auditLog.subtitle')}</p>
      </div>

      <form onSubmit={applyFilters} className={`${cardClass} p-4 sm:p-5 mb-6`}>
        <h2 className="text-base font-semibold text-foreground mb-4">
          {t('auditLog.filtersTitle')}
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
          <div>
            <label htmlFor="audit-filter-action" className={labelClass}>
              {t('auditLog.filterAction')}
            </label>
            <input
              id="audit-filter-action"
              type="text"
              value={draftFilters.action}
              onChange={(event) => updateDraftFilter('action', event.target.value)}
              placeholder={t('auditLog.filterActionPlaceholder')}
              className={inputClass}
            />
          </div>
          <div>
            <label htmlFor="audit-filter-entity-type" className={labelClass}>
              {t('auditLog.filterEntityType')}
            </label>
            <input
              id="audit-filter-entity-type"
              type="text"
              value={draftFilters.entityType}
              onChange={(event) => updateDraftFilter('entityType', event.target.value)}
              placeholder={t('auditLog.filterEntityTypePlaceholder')}
              className={inputClass}
            />
          </div>
          <div>
            <label htmlFor="audit-filter-entity-id" className={labelClass}>
              {t('auditLog.filterEntityId')}
            </label>
            <input
              id="audit-filter-entity-id"
              type="text"
              value={draftFilters.entityId}
              onChange={(event) => updateDraftFilter('entityId', event.target.value)}
              placeholder={t('auditLog.filterEntityIdPlaceholder')}
              className={inputClass}
            />
          </div>
          <div>
            <label htmlFor="audit-filter-user-id" className={labelClass}>
              {t('auditLog.filterUserId')}
            </label>
            <input
              id="audit-filter-user-id"
              type="text"
              value={draftFilters.userId}
              onChange={(event) => updateDraftFilter('userId', event.target.value)}
              placeholder={t('auditLog.filterUserIdPlaceholder')}
              className={inputClass}
            />
          </div>
        </div>
        <div className="flex justify-end gap-3 mt-4">
          <button type="button" onClick={resetFilters} className={btnSecondary}>
            {t('auditLog.resetFilters')}
          </button>
          <button type="submit" className={btnPrimary}>
            {t('auditLog.applyFilters')}
          </button>
        </div>
      </form>

      {error && (
        <div className={`mb-6 ${alertError} flex items-center justify-between gap-4 flex-wrap`}>
          <span>{error}</span>
          <button
            type="button"
            onClick={() => setReloadToken((current) => current + 1)}
            className={btnSmSecondary}
          >
            {t('auditLog.retry')}
          </button>
        </div>
      )}

      {loading ? (
        <div className="flex items-center justify-center h-64">
          <div className={spinnerClass}></div>
        </div>
      ) : items.length === 0 ? (
        !error && (
          <div className={`${cardClass} p-12 text-center`}>
            <ScrollText className="w-12 h-12 text-muted/40 mx-auto mb-4" />
            <p className="text-muted">{t('auditLog.empty')}</p>
          </div>
        )
      ) : (
        <div className={`${cardClass} overflow-hidden`}>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[980px]">
              <thead>
                <tr className="border-b border-border bg-surface-muted/50">
                  <th className={thClass}>{t('auditLog.colDate')}</th>
                  <th className={thClass}>{t('auditLog.colAction')}</th>
                  <th className={thClass}>{t('auditLog.colEntity')}</th>
                  <th className={thClass}>{t('auditLog.colUser')}</th>
                  <th className={thClass}>{t('auditLog.colApiKey')}</th>
                  <th className={thClass}>{t('auditLog.colIp')}</th>
                  <th className={`${thClass} text-right`}>{t('auditLog.colPayload')}</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => {
                  const expanded = expandedRows.has(item.id);
                  return (
                    <Fragment key={item.id}>
                      <tr className="border-b border-border/60 last:border-0 hover:bg-foreground/[0.02] transition-colors">
                        <td className={`${tdClass} text-muted whitespace-nowrap`}>
                          <time dateTime={item.created_at}>
                            {formatDateTime(item.created_at, locale)}
                          </time>
                        </td>
                        <td className={tdClass}>
                          <span className={badgePrimary}>{item.action}</span>
                        </td>
                        <td className={tdClass}>
                          <div className="font-medium text-foreground break-all">
                            {item.entity_type}
                          </div>
                          <div className="mt-0.5 font-mono text-xs text-muted break-all">
                            {item.entity_id}
                          </div>
                        </td>
                        <td className={`${tdClass} text-foreground break-all`}>{actorFor(item)}</td>
                        <td className={`${tdClass} font-mono text-xs text-muted break-all`}>
                          {item.api_key_id ?? '—'}
                        </td>
                        <td className={`${tdClass} text-muted whitespace-nowrap`}>
                          {item.ip ?? '—'}
                        </td>
                        <td className={`${tdClass} text-right`}>
                          {item.payload ? (
                            <button
                              type="button"
                              onClick={() => togglePayload(item.id)}
                              aria-expanded={expanded}
                              className={btnSmSecondary}
                            >
                              {expanded ? (
                                <ChevronDown className="w-4 h-4" />
                              ) : (
                                <ChevronRight className="w-4 h-4" />
                              )}
                              {expanded ? t('auditLog.hidePayload') : t('auditLog.showPayload')}
                            </button>
                          ) : (
                            <span className="text-muted">—</span>
                          )}
                        </td>
                      </tr>
                      {expanded && item.payload ? (
                        <tr className="border-b border-border/60 last:border-0">
                          <td colSpan={7} className="px-4 py-3 bg-surface-muted/40">
                            <div className="text-xs font-semibold uppercase tracking-wide text-muted/80">
                              {t('auditLog.payload')}
                            </div>
                            <pre className="mt-2 max-h-96 overflow-auto whitespace-pre-wrap break-words rounded-lg border border-border bg-background p-3 font-mono text-xs leading-5 text-foreground">
                              {formatPayload(item.payload, t('auditLog.masked'))}
                            </pre>
                          </td>
                        </tr>
                      ) : null}
                    </Fragment>
                  );
                })}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-center gap-3 p-4 border-t border-border">
            <button
              type="button"
              onClick={() => setPage((current) => Math.max(1, current - 1))}
              disabled={page === 1}
              className={btnSmSecondary}
            >
              {t('auditLog.previous')}
            </button>
            <span className="text-sm text-muted">
              {t('auditLog.pageOf', { page, total: totalPages })}
            </span>
            <button
              type="button"
              onClick={() => setPage((current) => Math.min(totalPages, current + 1))}
              disabled={page >= totalPages}
              className={btnSmSecondary}
            >
              {t('auditLog.next')}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

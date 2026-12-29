'use client';

import { createContext, useContext, useEffect, useRef, useState } from 'react';
import { Check, Search } from 'lucide-react';
import { apiFetch } from '@/lib/api';
import { useI18n } from '@/lib/i18n';
import { btnSmSecondary, inputClass, inputSmClass } from './ui';
import { labels } from './site-audit/labels';
import { relationLabels } from './relationLabels';

export const RelationLanguage = createContext<string | undefined>(undefined);

type Option = { type: string; slug: string; title: string; status: string };
type Result = { items: Option[]; has_more: boolean };
type Props = {
  id: string;
  type?: string | null;
  value: string;
  placeholder: string;
  required?: boolean;
  invalid: boolean;
  readOnly: boolean;
  onChange: (slug: string) => void;
};

export default function RelationPicker({
  id,
  type,
  value,
  placeholder,
  required,
  invalid,
  readOnly,
  onChange,
}: Props) {
  const { locale, t } = useI18n();
  const language = useContext(RelationLanguage) || locale;
  const l = relationLabels[locale];
  const text = labels[locale];
  const [open, show] = useState(false);
  const [query, search] = useState('');
  const [page, turn] = useState(1);
  const [attempt, retry] = useState(0);
  const [answer, update] = useState<{ key: string; result?: Result }>();
  const [selected, remember] = useState<Option>();
  const trigger = useRef<HTMLButtonElement>(null);
  const searchBox = useRef<HTMLInputElement>(null);
  const params = new URLSearchParams({ locale: language, q: query.trim(), page: String(page) });
  if (type) params.set('content_type', type);
  const key = params.toString();
  const current = answer?.key === key ? answer : undefined;
  const result = current?.result;
  const close = () => {
    show(false);
    trigger.current?.focus();
  };
  useEffect(() => {
    if (open) searchBox.current?.focus();
  }, [open]);
  useEffect(() => {
    if (!open || readOnly) return;
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const response = await apiFetch('/api/relations/options?' + key, {
          signal: controller.signal,
        });
        if (!response.ok) throw Error();
        const result: Result = await response.json();
        if (!controller.signal.aborted) update({ key, result });
      } catch {
        if (!controller.signal.aborted) update({ key });
      }
    }, 220);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [key, open, readOnly, attempt]);

  // Keep the stored slug editable for imports and targets that no longer exist.
  // A partial title query must never be saved in its place.
  return (
    <div className="min-w-0 space-y-2">
      <div className="flex flex-wrap gap-2">
        <input
          id={id}
          type="text"
          value={value}
          required={required}
          readOnly={readOnly}
          placeholder={placeholder}
          aria-invalid={invalid || undefined}
          aria-describedby={invalid ? id + '-error' : undefined}
          onChange={(e) => {
            remember(undefined);
            onChange(e.target.value);
          }}
          className={inputClass + ' min-w-0 flex-1 basis-36'}
        />
        {!readOnly && (
          <button
            type="button"
            className={btnSmSecondary}
            ref={trigger}
            data-testid={'relation-find-' + id}
            aria-expanded={open}
            aria-controls={open ? id + '-options' : undefined}
            onClick={() => {
              update(undefined);
              search('');
              turn(1);
              show(!open);
            }}
          >
            <Search size={15} aria-hidden />
            {open ? t('common.close') : l.find}
          </button>
        )}
      </div>
      {selected && selected.slug === value && (
        <p className="text-sm text-primary [overflow-wrap:anywhere]" role="status">
          <Check size={14} className="me-1 inline" aria-hidden />
          <bdi>{selected.title}</bdi>
        </p>
      )}
      {open && !readOnly && (
        <div
          id={id + '-options'}
          className="rounded-xl border border-border bg-surface-muted p-3 text-sm"
          onKeyDown={(e) => {
            if (e.key === 'Escape') {
              e.stopPropagation();
              e.preventDefault();
              close();
            }
          }}
        >
          <input
            type="search"
            className={inputSmClass}
            placeholder={text.search}
            ref={searchBox}
            aria-label={l.find + ' · ' + (type || t('fields.entry'))}
            data-testid={'relation-query-' + id}
            maxLength={200}
            autoComplete="off"
            value={query}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.nativeEvent.isComposing) e.preventDefault();
            }}
            onChange={(e) => {
              search(e.target.value);
              turn(1);
            }}
          />
          <div aria-live="polite" className="mt-2 text-muted">
            {!current ? (
              t('common.loading')
            ) : !result ? (
              <button
                type="button"
                className={btnSmSecondary}
                onClick={() => {
                  update(undefined);
                  retry((i) => i + 1);
                }}
              >
                {l.retry}
              </button>
            ) : !result.items.length ? (
              text.noResults
            ) : null}
          </div>
          {result && (
            <>
              <ul className="max-h-64 overflow-y-auto divide-y divide-border">
                {result.items.map((item) => (
                  <li key={item.type + '/' + item.slug}>
                    <button
                      type="button"
                      className="block w-full rounded-lg p-2 text-start hover:bg-surface focus-visible:ring-2 focus-visible:ring-ring [overflow-wrap:anywhere]"
                      data-testid={'relation-option-' + item.type + '-' + item.slug}
                      onClick={() => {
                        remember(item);
                        onChange(item.slug);
                        close();
                      }}
                    >
                      <bdi className="font-medium">{item.title}</bdi>
                      <span className="block text-xs text-muted">
                        <bdi dir="ltr">
                          {item.type} / {item.slug}
                        </bdi>{' '}
                        · {item.status === 'published' ? t('common.published') : t('common.draft')}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
              {(page > 1 || result.has_more) && (
                <div className="mt-2 flex flex-wrap justify-between gap-2">
                  <button
                    type="button"
                    disabled={page === 1}
                    className={btnSmSecondary}
                    onClick={() => {
                      turn(page - 1);
                      searchBox.current?.focus();
                    }}
                  >
                    {t('common.previous')}
                  </button>
                  <button
                    type="button"
                    disabled={!result.has_more}
                    className={btnSmSecondary}
                    onClick={() => {
                      turn(page + 1);
                      searchBox.current?.focus();
                    }}
                  >
                    {t('common.next')}
                  </button>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}

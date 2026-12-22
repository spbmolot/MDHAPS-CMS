'use client';

import Link from 'next/link';
import { Fragment, memo } from 'react';
import {
  ArrowRight,
  Check,
  CircleHelp,
  ClockAlert,
  Eye,
  Minus,
  Pencil,
  X,
  type LucideIcon,
} from 'lucide-react';
import { useAccess } from '@/lib/access';
import type { ContentTypeListItem } from '@/lib/contentTypes';
import { useI18n } from '@/lib/i18n';
import { btnPrimary, badgeMuted, thClass } from '@/components/ui';
import { centerLabels } from './labels';
import { type State, type Cell, type Entry, type Language, entryQuery, stateText } from './model';
import Diff from './Diff';
import styles from './Matrix.module.css';

export const signals: Record<State, { icon: LucideIcon; tone: string }> = {
  stale: { icon: ClockAlert, tone: 'bg-warning/10 text-warning' },
  unknown: { icon: CircleHelp, tone: 'bg-foreground/5 text-muted' },
  published: { icon: Check, tone: 'bg-success/10 text-success' },
  draft: { icon: Pencil, tone: 'bg-primary/10 text-primary' },
  review: { icon: Eye, tone: 'bg-accent/10 text-accent' },
  missing: { icon: Minus, tone: 'bg-surface-muted text-muted' },
};

export type Selected = { id: string; code: string };

function Details({
  row,
  language,
  cell,
  schema,
  close,
}: {
  row: Entry;
  language: Language;
  cell: Cell;
  schema?: ContentTypeListItem;
  close: () => void;
}) {
  const { locale, t } = useI18n();
  const { can } = useAccess();
  const l = centerLabels[locale];
  const { code } = language;
  const query = entryQuery(row);
  query.set('translation', code);
  const working = cell.status === 'published' && !can('translations:publish');
  const action = working ? t('editorial.work') : cell.state === 'missing' ? l.create : l.edit;
  const { icon: Icon, tone } = signals[cell.state];
  const status =
    cell.status === 'published'
      ? t('common.published')
      : cell.status === 'draft'
        ? t('common.draft')
        : t('translations.statusReview');
  return (
    <div
      className="min-w-0 space-y-3 border-s-[3px] border-primary bg-primary/5 px-4 py-4 sm:px-5"
      data-testid="translation-details"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="font-semibold">
              <bdi lang={code}>{language.native_name || language.name}</bdi>
            </h3>
            <span
              className={
                'inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-semibold ' + tone
              }
            >
              <Icon size={14} aria-hidden />
              {stateText(cell.state, l, t)}
            </span>
            {cell.status && cell.status !== cell.state && (
              <span className={badgeMuted}>{status}</span>
            )}
          </div>
          {cell.version != null && (
            <div className="mt-1 flex flex-wrap items-center gap-x-2 text-xs leading-5 text-muted">
              <span>
                {l.version} <bdi>v{cell.version}</bdi>
              </span>
              {cell.source_version != null && (
                <>
                  <span aria-hidden>·</span>
                  {t('editorial.source')}
                  <span className="inline-flex items-center gap-1.5" dir="ltr">
                    v{cell.source_version}
                    {row.version !== cell.source_version && (
                      <>
                        <ArrowRight aria-hidden size={12} />v{row.version}
                      </>
                    )}
                  </span>
                </>
              )}
            </div>
          )}
        </div>
        <div className="flex items-center gap-2">
          {can('translations:write') && !(working && language.is_default) && (
            <Link
              href={'/content/' + (working ? 'work' : 'edit') + '?' + query}
              className={btnPrimary}
              data-testid="translation-edit"
            >
              <Pencil size={15} aria-hidden />
              {action}
            </Link>
          )}
          <button
            className="rounded-lg p-2 text-muted hover:bg-foreground/5 hover:text-foreground"
            type="button"
            aria-label={t('common.close')}
            onClick={close}
          >
            <X size={18} aria-hidden />
          </button>
        </div>
      </div>
      {cell.state === 'stale' ? (
        <Diff
          key={JSON.stringify([row.id, code, cell.version, row.version])}
          contentType={row.content_type}
          slug={row.slug}
          language={code}
          sourceVersion={cell.source_version}
          currentVersion={row.version}
          fieldLabels={new Map(schema?.fields.map((field) => [field.name, field.label]))}
        />
      ) : (
        <p className="text-sm text-muted">
          {cell.state === 'missing'
            ? l.newTranslation
            : cell.state === 'unknown'
              ? l.manual
              : l.current}
        </p>
      )}
    </div>
  );
}

type Props = {
  rows: Entry[];
  contentTypes: ContentTypeListItem[];
  languages: Language[];
  selected: Selected | null;
  select: (next: Selected | null) => void;
  filter: string;
};

function Matrix({ rows, languages, selected, select, filter, contentTypes }: Props) {
  const { t, locale } = useI18n();
  const l = centerLabels[locale];
  const compact = languages.length > 3;
  return (
    <div className={styles.wrap}>
      <table className={styles.grid} aria-label={l.title}>
        <thead>
          <tr>
            <th scope="col" className={thClass + ' ' + styles.name}>
              {t('editorial.source')}
            </th>
            {languages.map((x) => (
              <th
                scope="col"
                key={x.code}
                className="bg-surface-muted/60 px-1 py-3 text-center text-xs font-semibold text-muted"
                title={x.native_name || x.name}
              >
                {compact ? (
                  <span dir="ltr" className="uppercase">
                    {x.code}
                  </span>
                ) : (
                  <bdi lang={x.code}>{x.native_name || x.name}</bdi>
                )}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const chosen =
              row.id === selected?.id ? languages.find((x) => x.code === selected.code) : undefined;
            const active = chosen && row.translations[chosen.code];
            const anchor = 'translation-' + row.id;
            return (
              <Fragment key={row.id}>
                <tr
                  className={
                    'border-t border-border ' +
                    (active ? 'bg-primary/5' : 'hover:bg-surface-muted/40')
                  }
                >
                  <th
                    scope="row"
                    className={styles.name + ' px-4 py-3 text-start text-sm font-normal'}
                  >
                    <Link
                      href={'/content/edit?' + entryQuery(row)}
                      prefetch={false}
                      className="break-words font-semibold hover:text-primary hover:underline"
                    >
                      <bdi>{row.title || row.slug}</bdi>
                    </Link>
                    <div className="mt-1 flex flex-wrap items-center gap-x-2 text-xs text-muted">
                      <bdi className="break-all">
                        {row.content_type} / {row.slug}
                      </bdi>
                      <span dir="ltr">v{row.version}</span>
                      {row.status === 'draft' && <span>{t('common.draft')}</span>}
                    </div>
                  </th>
                  {languages.map((lang) => {
                    const { code } = lang;
                    const cell = row.translations[code];
                    if (!cell)
                      return (
                        <td key={code} className="text-center text-muted">
                          <span className={styles.code}>{code} </span>—
                        </td>
                      );
                    const { icon: Icon, tone } = signals[cell.state];
                    const expanded = chosen === lang;
                    const text = stateText(cell.state, l, t);
                    const label = (lang.native_name || lang.name) + ' · ' + text;
                    return (
                      <td key={code} className="px-1 py-2 text-center">
                        <button
                          type="button"
                          className={
                            styles.cell +
                            ' ' +
                            tone +
                            (expanded
                              ? ' ring-2 ring-primary ring-offset-2 ring-offset-surface'
                              : '') +
                            (filter && filter !== cell.state && !expanded ? ' opacity-60' : '')
                          }
                          data-testid={'translation-cell-' + row.slug + '-' + code}
                          data-state={cell.state}
                          aria-label={(row.title || row.slug) + ' · ' + label}
                          title={label}
                          aria-expanded={expanded}
                          aria-controls={expanded ? anchor : undefined}
                          onClick={() => select(expanded ? null : { id: row.id, code })}
                        >
                          <Icon size={17} strokeWidth={2.2} aria-hidden />
                          <span dir="ltr" className={styles.code}>
                            {code}
                          </span>
                          {!compact && <span className={styles.text}>{text}</span>}
                        </button>
                      </td>
                    );
                  })}
                </tr>
                {active && chosen && (
                  <tr className={styles.details}>
                    <td colSpan={languages.length + 1} id={anchor}>
                      <Details
                        row={row}
                        schema={contentTypes.find((c) => c.name === row.content_type)}
                        language={chosen}
                        cell={active}
                        close={() => select(null)}
                      />
                    </td>
                  </tr>
                )}
              </Fragment>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export default memo(Matrix);

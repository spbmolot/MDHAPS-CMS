'use client';
import { useState } from 'react';
import {
  ArrowUpRight,
  ClipboardList,
  Copy,
  Eye,
  Inbox,
  LayoutTemplate,
  Mail,
  MousePointer2,
  Plus,
  SquarePen,
  Trophy,
  X,
} from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import { previewSiteUrl } from '@/lib/preview';
import {
  badgeMuted,
  badgeSuccess,
  badgeWarning,
  btnSecondary,
  btnSmSecondary,
  cardClass,
  cardTitleClass,
} from '@/components/ui';
import { labels } from './labels';
import { localized, type Catalog, type Form } from './types';
import type { Template } from './presets';

export function Templates({
  catalog,
  start,
  close,
}: {
  catalog: Catalog;
  start: (value: Template) => void;
  close: () => void;
}) {
  const { t, locale } = useI18n();
  const l = labels[locale];
  return (
    <section className={cardClass + ' p-5'}>
      <header className="mb-4 flex items-center justify-between gap-3">
        <h2 className={cardTitleClass}>{catalog.forms.length ? l.start : l.noForms}</h2>
        {!!catalog.forms.length && (
          <button
            onClick={close}
            aria-label={t('common.close')}
            className="rounded-lg p-1.5 text-muted hover:bg-surface-muted"
          >
            <X size={17} />
          </button>
        )}
      </header>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        {(['consultation', 'contact', 'blank'] as const).map((name, i) => {
          const Icon = [LayoutTemplate, Mail, Plus][i];
          return (
            <button
              key={name}
              type="button"
              className="group flex min-w-0 flex-col items-start gap-1.5 rounded-xl border border-border bg-surface p-4 text-start hover:border-primary/60 hover:bg-primary/5"
              data-testid={'forms-template-' + name}
              onClick={() => start(name)}
            >
              <span className="mb-2 flex w-full items-center justify-between">
                <span className="grid size-10 place-items-center rounded-xl bg-primary/10 text-primary">
                  <Icon size={21} />
                </span>
                <ArrowUpRight
                  size={18}
                  className="text-muted group-hover:text-primary rtl:-rotate-90"
                />
              </span>
              <span className="font-semibold">{l[name]}</span>
              <span className="text-sm text-muted">
                {[l.intro, [l.text, l.email, l.textarea].join(' · '), l.add][i]}
              </span>
            </button>
          );
        })}
      </div>
    </section>
  );
}

export const formUrl = (slug: string, locale: string) =>
  previewSiteUrl() + '/' + locale + '/forms/' + encodeURIComponent(slug);
export function Overview({
  catalog,
  start,
  see,
}: {
  catalog: Catalog;
  start: (form: Form) => void;
  see?: (id: string) => void;
}) {
  const { t, locale } = useI18n();
  const l = labels[locale];
  const { forms } = catalog;
  const [copy, setCopy] = useState<{ id: string; ok: boolean }>();
  const views = forms.reduce((s, f) => s + f.views, 0);
  const submissions = forms.reduce((s, f) => s + f.submissions, 0);
  const won = forms.reduce((s, f) => s + (f.counts.won || 0), 0);
  const number = new Intl.NumberFormat(locale);
  const rate = (v: number, s: number) =>
    v
      ? new Intl.NumberFormat(locale, { style: 'percent', maximumFractionDigits: 1 }).format(s / v)
      : '—';
  const stats = [
    [Eye, l.views, number.format(views)],
    [Inbox, l.received, number.format(submissions)],
    [MousePointer2, l.rate, rate(views, submissions)],
    [Trophy, l.won, number.format(won)],
  ] as const;
  return (
    <>
      <dl className={cardClass + ' grid grid-cols-2 overflow-hidden lg:grid-cols-4'}>
        {stats.map(([Icon, label, value], i) => (
          <div
            key={label}
            className={
              'flex min-w-0 flex-col gap-2 p-4 sm:p-5 ' +
              (i === 2 ? 'bg-primary/5 text-primary' : '')
            }
            title={i === 2 ? l.rules : undefined}
          >
            <dt className="flex items-center gap-2 text-sm font-medium text-muted">
              <Icon className="shrink-0" size={16} />
              {label}
            </dt>
            <dd className="break-words text-2xl font-bold tabular-nums tracking-tight">{value}</dd>
          </div>
        ))}
      </dl>
      <section className={cardClass + ' divide-y divide-border'}>
        {forms.map((form) => {
          const href = formUrl(form.slug, locale);
          const blocked = catalog.blocked_forms?.includes(form.id);
          return (
            <article key={form.id} data-testid={'forms-card-' + form.slug} className="p-5 sm:p-6">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div className="flex min-w-0 gap-3">
                  <span className="hidden size-11 shrink-0 place-items-center rounded-xl bg-primary/10 text-primary sm:grid">
                    <ClipboardList size={21} />
                  </span>
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className={cardTitleClass + ' [overflow-wrap:anywhere]'}>
                        <bdi>{localized(form.title, locale)}</bdi>
                      </h2>
                      <span
                        className={
                          blocked ? badgeWarning : form.published ? badgeSuccess : badgeMuted
                        }
                      >
                        {blocked ? l.emptyChoices : form.published ? l.live : t('common.draft')}
                      </span>
                    </div>
                    {blocked && (
                      <p className="mt-1 max-w-lg text-sm text-muted">{l.catalogEmpty}</p>
                    )}
                    <p className="mt-1 break-all text-xs text-muted">
                      <bdi dir="ltr">/forms/{form.slug}</bdi> · {l.fields} {form.fields.length}
                    </p>
                  </div>
                </div>
                <div className="flex flex-wrap gap-2">
                  {form.published && (
                    <>
                      <button
                        type="button"
                        className={btnSecondary}
                        title={l.copy}
                        aria-label={l.copy}
                        onClick={async () => {
                          try {
                            await navigator.clipboard.writeText(href);
                            setCopy({ id: form.id, ok: true });
                          } catch {
                            setCopy({ id: form.id, ok: false });
                          }
                        }}
                      >
                        <Copy size={15} />
                      </button>
                      <a
                        href={href}
                        data-testid="forms-open"
                        className={btnSecondary}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        {l.open}
                        <ArrowUpRight size={15} />
                      </a>
                    </>
                  )}
                  <button
                    onClick={() => start(form)}
                    className={btnSecondary}
                    data-testid="forms-edit"
                  >
                    <SquarePen size={15} />
                    {l.edit}
                  </button>
                </div>
              </div>
              {copy?.id === form.id && (
                <p className="mt-2 break-all text-sm text-muted" role="status">
                  {copy.ok ? l.linkCopied : l.copyError} · <bdi>{href}</bdi>
                </p>
              )}
              <div className="mt-5 flex flex-wrap items-center justify-between gap-4">
                <dl className="flex flex-wrap items-center gap-x-6 gap-y-3 text-sm">
                  {[
                    [l.views, form.views],
                    [t('nav.leads'), form.submissions],
                    [l.rate, rate(form.views, form.submissions)],
                    [l.won, form.counts.won || 0],
                  ].map(([key, value]) => (
                    <div className="inline-flex items-center gap-2" key={key}>
                      <dt className="text-muted">{key}</dt>
                      <dd className="font-semibold tabular-nums">{value}</dd>
                    </div>
                  ))}
                </dl>
                {see && (
                  <button
                    data-testid="forms-inbox"
                    onClick={() => see(form.id)}
                    className={btnSmSecondary + ' text-primary'}
                  >
                    <Inbox size={15} />
                    {t('nav.leads')}
                    {!!form.counts.new && (
                      <span className="rounded bg-primary/10 px-1.5">
                        {l.new} · {form.counts.new}
                      </span>
                    )}
                  </button>
                )}
              </div>
            </article>
          );
        })}
      </section>
    </>
  );
}

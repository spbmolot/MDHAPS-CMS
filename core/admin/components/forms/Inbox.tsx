'use client';

import { useEffect, useState } from 'react';
import {
  CalendarClock,
  Check,
  Download,
  Globe2,
  History,
  Inbox as InboxIcon,
  Paperclip,
  RotateCw,
  ShieldCheck,
  Trash2,
} from 'lucide-react';
import { crmLabels } from './crmLabels';
import { apiFetch } from '@/lib/api';
import { useI18n, LOCALE_NAMES, type LocaleCode } from '@/lib/i18n';
import {
  alertError,
  alertSuccess,
  badgeBase,
  btnPrimary,
  btnSecondary,
  btnSmDanger,
  cardClass,
  cardTitleClass,
  inputSmClass,
  labelClass,
} from '@/components/ui';
import {
  api,
  dateLabel,
  errorText,
  leadPath,
  localized,
  statuses,
  type Catalog,
  type Field,
  type InboxData,
  type Lead,
  type Status,
} from './types';
import { labels } from './labels';

type Props = {
  catalog: Catalog;
  initialForm: string;
  leadId: string | null;
  revision: number;
  changed: () => void;
  focus: (form: string, id: string, replace?: boolean) => void;
};

function badge(status: Status) {
  return (
    badgeBase +
    ' ' +
    {
      new: 'bg-primary/10 text-primary',
      in_progress: 'bg-warning/10 text-warning',
      won: 'bg-success/10 text-success',
      lost: 'bg-surface-muted text-muted',
      spam: 'bg-danger/10 text-danger',
    }[status]
  );
}

function name(lead: Lead, locale: string) {
  const field =
    lead.fields.find((f) => f.type === 'text' && lead.values[f.key]) ||
    lead.fields.find((f) => ['email', 'tel'].includes(f.type) && lead.values[f.key]);
  return field ? lead.values[field.key] : localized(lead.form_title, locale);
}

export function Inbox({ catalog, initialForm, leadId, revision, focus, changed }: Props) {
  const { t, locale } = useI18n();
  const l = labels[locale];
  const [status, setStatus] = useState('');
  const [offset, setOffset] = useState(0);
  const [data, setData] = useState<InboxData>();
  const [failed, setFailed] = useState(false);
  const [direct, setDirect] = useState<Lead>();
  const [blocked, setBlocked] = useState(false);
  const limit = 20;
  useEffect(() => {
    const ctrl = new AbortController();
    const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
    if (initialForm) query.set('form_id', initialForm);
    if (status) query.set('status', status);
    setFailed(false);
    api<InboxData>('/api/leads?' + query, { signal: ctrl.signal })
      .then((result) => {
        if (ctrl.signal.aborted) return;
        if (offset > 0 && result.total <= offset) {
          setOffset(Math.max(0, offset - limit));
          return;
        }
        setData(result);
      })
      .catch(() => {
        if (!ctrl.signal.aborted) {
          setFailed(true);
          setData(undefined);
        }
      });
    return () => ctrl.abort();
  }, [revision, initialForm, status, offset]);
  useEffect(() => {
    const ctrl = new AbortController();
    setBlocked(false);
    if (!leadId) {
      setDirect(undefined);
      return;
    }
    api<Lead>(leadPath(leadId), { signal: ctrl.signal })
      .then((item) => {
        if (!ctrl.signal.aborted) setDirect(item);
      })
      .catch(() => {
        if (!ctrl.signal.aborted) {
          setBlocked(true);
          setDirect(undefined);
        }
      });
    return () => ctrl.abort();
  }, [leadId, revision]);
  function reset(form: string, next: string, start = 0) {
    setStatus(next);
    setOffset(start);
    setData(undefined);
    focus(form, '', true);
  }
  const current = leadId ? (direct?.id === leadId ? direct : undefined) : data?.items[0];
  return (
    <>
      <div className="flex flex-wrap items-center gap-3">
        <select
          aria-label={l.all}
          className={inputSmClass + ' min-w-0 sm:max-w-72'}
          data-testid="leads-filter"
          value={initialForm}
          onChange={(e) => reset(e.target.value, status)}
        >
          <option value="">{l.all}</option>
          {catalog.forms.map((form) => (
            <option key={form.id} value={form.id}>
              {localized(form.title, locale)}
            </option>
          ))}
        </select>
        <select
          aria-label={l.status}
          data-testid="leads-status-filter"
          className={inputSmClass + ' min-w-0 sm:max-w-52'}
          value={status}
          onChange={(e) => reset(initialForm, e.target.value)}
        >
          <option value="">{l.status}</option>
          {statuses.map((s) => (
            <option key={s} value={s}>
              {l[s]}
            </option>
          ))}
        </select>
        {data && (
          <span className="text-sm text-muted sm:ms-auto">
            {t('nav.leads')} · {data.total}
          </span>
        )}
      </div>
      {failed || blocked ? (
        <p role="alert" className={alertError}>
          {l.failedAction}
        </p>
      ) : null}
      {!failed && !data && <p role="status">{t('common.loading')}</p>}
      {data &&
        (data.items.length || leadId ? (
          <div className="grid min-w-0 items-start gap-4 lg:grid-cols-[minmax(16rem,32%)_minmax(0,1fr)]">
            <section className={cardClass + ' min-w-0 p-2'}>
              <div className="max-h-[40vh] space-y-1 overflow-y-auto lg:max-h-[67vh]">
                {data.items.map((lead) => (
                  <button
                    key={lead.id}
                    data-testid={'lead-row-' + lead.id}
                    aria-pressed={current?.id === lead.id}
                    className={
                      'block w-full min-w-0 space-y-2 rounded-xl border p-3 text-start ' +
                      (current?.id === lead.id
                        ? 'border-primary/30 bg-primary/5'
                        : 'border-transparent hover:bg-surface-muted')
                    }
                    onClick={() => focus(initialForm, lead.id)}
                  >
                    <span className="flex min-w-0 items-center gap-2">
                      <bdi className="truncate text-sm font-semibold">{name(lead, locale)}</bdi>
                      {!!lead.files.length && (
                        <Paperclip className="shrink-0 text-muted" size={14} />
                      )}
                    </span>
                    <span className="block truncate text-xs text-muted">
                      <bdi>{localized(lead.form_title, locale)}</bdi> · {lead.locale.toUpperCase()}
                    </span>
                    <span className="flex flex-wrap items-center justify-between gap-1.5">
                      <span className={badge(lead.status)}>{l[lead.status]}</span>
                      <time className="text-xs text-muted" dateTime={lead.created_at}>
                        {dateLabel(lead.created_at, locale)}
                      </time>
                    </span>
                  </button>
                ))}
                {!data.items.length && <p className="p-3 text-sm text-muted">{l.empty}</p>}
              </div>
              {data.total > limit && (
                <div className="flex flex-wrap justify-between gap-1 p-2">
                  <button
                    className={btnSecondary}
                    disabled={offset === 0}
                    onClick={() => reset(initialForm, status, offset - limit)}
                  >
                    {t('common.previous')}
                  </button>
                  <button
                    className={btnSecondary}
                    disabled={offset + limit >= data.total}
                    onClick={() => reset(initialForm, status, offset + limit)}
                  >
                    {t('common.next')}
                  </button>
                </div>
              )}
            </section>
            {!failed && !blocked && current && (
              <LeadCard
                lead={current}
                key={current.id + ':' + current.version}
                done={(nextStatus) => {
                  if (!nextStatus || (status && nextStatus !== status)) {
                    setDirect(undefined);
                    setData(undefined);
                    focus(initialForm, '', true);
                  }
                  changed();
                }}
              />
            )}
          </div>
        ) : (
          <div className={cardClass + ' flex flex-col items-center gap-3 p-12 text-sm text-muted'}>
            <InboxIcon size={28} />
            {l.empty}
          </div>
        ))}
    </>
  );
}

function LeadCard({ lead, done }: { lead: Lead; done: (nextStatus?: Status) => void }) {
  const { t, locale } = useI18n();
  const l = labels[locale];
  const [note, setNote] = useState(lead.note);
  const [status, setStatus] = useState(lead.status);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [saved, setSaved] = useState(false);
  const path = leadPath(lead.id);
  const crm = crmLabels[locale];
  const uncertain = lead.deliveries.find(
    (item) => item.channel === 'crm' && item.status === 'reconcile'
  );
  function reconcile(decision: 'received' | 'resend') {
    if (!uncertain || busy || lead.status === 'spam') return;
    if (!window.confirm(decision === 'received' ? crm.confirmReceived : crm.confirmResend)) return;
    void work(async () => {
      await api(path + '/reconcile', {
        method: 'POST',
        body: { decision, attempts: uncertain.attempts },
      });
      done(lead.status);
    });
  }
  async function work(job: () => Promise<void>) {
    if (busy) return;
    setError('');
    setSaved(false);
    setBusy(true);
    try {
      await job();
    } catch (e) {
      setError(errorText(e, l));
    } finally {
      setBusy(false);
    }
  }
  async function download(file: Lead['files'][number]) {
    const res = await apiFetch(path + '/files/' + encodeURIComponent(file.id));
    if (!res.ok) throw new Error();
    const url = URL.createObjectURL(await res.blob());
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = file.name;
    anchor.click();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }
  function value(field: Field) {
    const v = lead.values[field.key];
    if (field.type === 'checkbox') return v === 'true' ? l.checked : l.unchecked;
    const option = field.options?.find((o) => o.value === v);
    return option ? localized(option.label, locale) : v;
  }
  const channelName = { email: l.email, telegram: 'Telegram', crm: 'CRM' };
  return (
    <article
      className={cardClass + ' min-w-0 divide-y divide-border'}
      data-testid="lead-detail"
      data-lead={lead.id}
    >
      <section className="space-y-4 p-5 sm:p-6">
        <header>
          <p className="text-sm text-muted [overflow-wrap:anywhere]">
            <bdi>{localized(lead.form_title, locale)}</bdi> · v{lead.form_version}
          </p>
          <div className="mt-1 flex flex-wrap items-center gap-2">
            <h2 className="text-xl font-bold [overflow-wrap:anywhere]">
              <bdi>{name(lead, locale)}</bdi>
            </h2>
            <span className={badge(lead.status)} data-testid="lead-current-status">
              {l[lead.status]}
            </span>
          </div>
          <div className="mt-2 flex flex-wrap gap-x-4 gap-y-2 text-xs text-muted">
            <span className="inline-flex items-center gap-1.5">
              <CalendarClock size={14} />
              {dateLabel(lead.created_at, locale)}
            </span>
            <span className="inline-flex items-center gap-1.5">
              <Globe2 size={14} />
              {LOCALE_NAMES[lead.locale as LocaleCode] || lead.locale}
            </span>
            <span
              title={dateLabel(lead.consent_at, locale)}
              className="inline-flex items-center gap-1.5"
            >
              <ShieldCheck size={14} />
              {l.consent}
            </span>
          </div>
          <div className="text-xs text-muted [overflow-wrap:anywhere]">
            ID ·{' '}
            <bdi dir="ltr" className="select-all font-mono">
              {lead.id}
            </bdi>
          </div>
        </header>
        <dl className="grid grid-cols-1 gap-4 rounded-xl bg-surface-muted/70 p-4 sm:grid-cols-2">
          {lead.fields
            .filter((f) => f.type !== 'file' && Object.hasOwn(lead.values, f.key))
            .map((field) => (
              <div
                key={field.key}
                className={
                  'min-w-0 [overflow-wrap:anywhere] ' +
                  (field.type === 'textarea' ? 'sm:col-span-2' : '')
                }
              >
                <dt className="text-xs text-muted">
                  <bdi>{localized(field.label, locale)}</bdi>
                </dt>
                <dd
                  className="mt-1 whitespace-pre-wrap text-sm font-medium"
                  data-testid={'lead-value-' + field.key}
                >
                  <bdi>{field.offer?.title || value(field)}</bdi>
                  {field.offer && (
                    <div className="text-sm font-normal" data-testid={'lead-offer-' + field.key}>
                      {field.offer.previous && (
                        <div className="text-muted">
                          {l.previousOffer} · <bdi>{field.offer.previous.title}</bdi> ·{' '}
                          {field.offer.previous.duration && (
                            <>
                              <bdi>{field.offer.previous.duration}</bdi> ·{' '}
                            </>
                          )}
                          <bdi>
                            v{field.offer.previous.version}
                            {field.offer.previous.translation_version &&
                              ' / ' + lead.locale + ' v' + field.offer.previous.translation_version}
                          </bdi>
                        </div>
                      )}
                      {field.offer.duration && (
                        <>
                          {l.offerDuration} · <bdi>{field.offer.duration}</bdi> ·{' '}
                        </>
                      )}
                      <bdi>
                        v{field.offer.version}
                        {field.offer.translation_version &&
                          ' / ' + lead.locale + ' v' + field.offer.translation_version}
                      </bdi>
                    </div>
                  )}
                </dd>
              </div>
            ))}
        </dl>
        {lead.files.map((file) => (
          <button
            key={file.id}
            data-testid={'lead-file-' + file.key}
            className={btnSecondary + ' max-w-full'}
            disabled={busy}
            onClick={() => work(() => download(file))}
          >
            <Download size={16} className="shrink-0" />
            <bdi className="truncate">{file.name}</bdi>{' '}
            <span className="shrink-0 text-xs text-muted">
              {new Intl.NumberFormat(locale, {
                style: 'unit',
                unit: 'kilobyte',
                maximumFractionDigits: 1,
              }).format(file.size / 1000)}
            </span>
          </button>
        ))}
      </section>
      <section className="space-y-4 p-5 sm:p-6">
        <label className="block">
          <span className={labelClass}>{t('content.colStatus')}</span>
          <select
            className={inputSmClass}
            data-testid="lead-status"
            disabled={busy}
            value={status}
            onChange={(e) => setStatus(e.target.value as Status)}
          >
            {statuses.map((s) => (
              <option key={s} value={s}>
                {l[s]}
              </option>
            ))}
          </select>
        </label>
        <label className="block">
          <span className={labelClass}>{l.note}</span>
          <textarea
            dir="auto"
            className={inputSmClass}
            data-testid="lead-note"
            maxLength={5000}
            value={note}
            disabled={busy}
            onChange={(e) => setNote(e.target.value)}
            rows={3}
          />
        </label>
        {error && (
          <p role="alert" className={alertError}>
            {error}
          </p>
        )}
        {saved && (
          <p role="status" className={alertSuccess}>
            {l.pending}
          </p>
        )}
        <div className="flex flex-wrap items-center justify-between gap-2">
          <button
            className={btnPrimary}
            data-testid="lead-save"
            disabled={busy || (note === lead.note && status === lead.status)}
            onClick={() =>
              work(async () => {
                await api(path, { method: 'PATCH', body: { version: lead.version, status, note } });
                done(status);
              })
            }
          >
            <Check size={16} />
            {t('common.saveChanges')}
          </button>
          <button
            className={btnSmDanger}
            data-testid="lead-delete"
            disabled={busy}
            onClick={() => {
              if (confirm(l.deleteConfirm))
                void work(async () => {
                  await api(path + '?version=' + lead.version, { method: 'DELETE' });
                  done();
                });
            }}
          >
            <Trash2 size={15} />
            {t('common.delete')}
          </button>
        </div>
      </section>
      {!!lead.deliveries.length && (
        <section className="space-y-2 p-5 sm:p-6">
          <h3 className={cardTitleClass}>{l.delivery}</h3>
          {lead.deliveries.map((item) => (
            <p key={item.channel} className="flex items-center justify-between text-sm">
              {channelName[item.channel]}
              <span
                className={
                  item.status === 'failed' || item.status === 'reconcile'
                    ? 'text-danger'
                    : 'text-muted'
                }
              >
                {item.status === 'reconcile' ? crm.review : l[item.status]} · {item.attempts}
              </span>
            </p>
          ))}
          {lead.status !== 'spam' && uncertain && (
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                className={btnSecondary}
                data-testid="crm-received"
                disabled={busy}
                onClick={() => reconcile('received')}
              >
                <Check size={15} /> {crm.received}
              </button>
              <button
                type="button"
                className={btnSecondary}
                data-testid="crm-resend"
                disabled={busy}
                onClick={() => reconcile('resend')}
              >
                <RotateCw size={15} /> {crm.resend}
              </button>
            </div>
          )}
          {lead.status !== 'spam' && lead.deliveries.some((item) => item.status === 'failed') && (
            <button
              className={btnSecondary}
              disabled={busy}
              onClick={() =>
                work(async () => {
                  const { queued } = await api<{ queued: number }>(path + '/retry', {
                    method: 'POST',
                  });
                  if (queued) setSaved(true);
                  else setError(l.unavailable);
                  done(lead.status);
                })
              }
            >
              <RotateCw size={15} />
              {l.retry}
            </button>
          )}
        </section>
      )}
      <details className="p-5 sm:p-6">
        <summary className="cursor-pointer text-sm font-semibold">
          <History className="mx-1 inline" size={15} /> {l.history} · {lead.history.length}
        </summary>
        <ol className="mt-3 divide-y divide-border">
          {[...lead.history].reverse().map((item, i) => (
            <li key={i} className="space-y-1 py-2 text-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className={badge(item.status)}>{l[item.status]}</span>
                <time dateTime={item.at} className="text-xs text-muted">
                  {dateLabel(item.at, locale)}
                </time>
              </div>
              {item.note && (
                <p className="whitespace-pre-line [overflow-wrap:anywhere]" dir="auto">
                  {item.note}
                </p>
              )}
            </li>
          ))}
        </ol>
      </details>
    </article>
  );
}

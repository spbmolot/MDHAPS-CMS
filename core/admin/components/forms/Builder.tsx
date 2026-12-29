'use client';

import { useEffect, useState } from 'react';
import { ArrowLeft, Eye, FolderCog, Globe2, Pencil, Save, Settings2 } from 'lucide-react';
import {
  LOCALE_ORDER,
  LOCALE_NAMES,
  isSupportedLocale,
  useI18n,
  type LocaleCode,
} from '@/lib/i18n';
import { formLabels } from '@/components/analytics/formLabels';
import {
  alertError,
  btnPrimary,
  btnSecondary,
  cardClass,
  cardTitleClass,
  checkboxClass,
  inputSmClass,
  labelClass,
  pageTitleClass,
} from '@/components/ui';
import { labels } from './labels';
import { Canvas } from './Canvas';
import { icons, FieldEditor, Translation } from './FieldEditor';
import {
  api,
  channels,
  errorText,
  fieldTypes,
  localized,
  newKey,
  newPosition,
  type Catalog,
  type Field,
  type FieldType,
  type Form,
  type FormInput,
} from './types';
import { fromTemplate, type Template } from './presets';

function editable(input: Form | Template, forms: Form[]): FormInput {
  if (typeof input === 'string') {
    const draft = fromTemplate(input);
    if (draft.slug && forms.some((form) => form.slug === draft.slug)) {
      let num = 2;
      while (forms.some((form) => form.slug === draft.slug + '-' + num)) num++;
      draft.slug += '-' + num;
    }
    return draft;
  }
  const { slug, title, description, submit_label, fields, published, channels } = input;
  return { slug, title, description, submit_label, fields, published, channels };
}
type Props = {
  initial: Form | Template;
  catalog: Catalog;
  close: (saved: boolean) => void;
  report?: { locale: string | null; field: string | null; version: number };
};

export function Builder({ initial, catalog, close, report }: Props) {
  const { locale, t } = useI18n();
  const l = labels[locale];
  const [language, setLanguage] = useState<LocaleCode>(
    report?.locale && isSupportedLocale(report.locale) ? report.locale : locale
  );
  const [base] = useState(() => editable(initial, catalog.forms));
  const [draft, setDraft] = useState(base);
  const [busy, setBusy] = useState(false);
  const [error, warn] = useState('');
  const [active, pick] = useState(
    () => base.fields.find((field) => field.key === report?.field)?.key || ''
  );
  const [preview, setPreview] = useState(false);
  const dirty = draft !== base;
  const { fields } = draft;
  const selected = fields.find((f) => f.key === active);
  const current = typeof initial !== 'string' ? initial : null;
  const valid =
    draft.slug.length <= 63 &&
    /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(draft.slug) &&
    localized(draft.title, language) &&
    localized(draft.submit_label, language) &&
    fields.length &&
    fields.every(
      (f) => localized(f.label, language) && f.options.every((o) => localized(o.label, language))
    );
  useEffect(() => {
    if (!dirty) return;
    function leave(e: BeforeUnloadEvent) {
      e.preventDefault();
      e.returnValue = true;
    }
    window.addEventListener('beforeunload', leave);
    return () => window.removeEventListener('beforeunload', leave);
  }, [dirty]);
  function change(patch: Partial<FormInput>) {
    warn('');
    setDraft({ ...draft, ...patch });
  }
  function move(from: number, to: number) {
    const next = newPosition(fields, from, to);
    if (!next) return warn(l.order);
    change({ fields: next });
    pick(fields[from].key);
  }
  function remove(field: Field) {
    if (fields.some((f) => f.condition?.field === field.key)) return warn(l.remove);
    change({ fields: fields.filter((f) => f.key !== field.key) });
    if (active === field.key) pick('');
  }
  function add(type: FieldType) {
    const key = newKey(type, fields);
    const options =
      type === 'select'
        ? [1, 2].map((n) => ({
            value: 'option_' + n,
            label: { [language]: labels[language].option + ' ' + n },
          }))
        : [];
    const field: Field = {
      key,
      type,
      options,
      required: false,
      label: { [language]: labels[language][type] },
      condition: null,
    };
    change({ fields: [...fields, field] });
    pick(key);
    setPreview(false);
  }
  async function save() {
    if (!valid) return warn(l.invalid);
    setBusy(true);
    try {
      if (current)
        await api('/api/forms/' + current.id, {
          method: 'PUT',
          body: { ...draft, version: current.version },
        });
      else await api('/api/forms', { method: 'POST', body: draft });
      close(true);
    } catch (err) {
      warn(errorText(err, l));
      setBusy(false);
    }
  }
  const sidebar = cardClass + ' min-w-0 space-y-4 p-4 sm:p-5';
  return (
    <div data-testid="forms-builder" className="min-w-0 space-y-5">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex min-w-0 items-center gap-3">
          <button
            type="button"
            className={btnSecondary}
            disabled={busy}
            title={t('common.cancel')}
            aria-label={t('common.cancel')}
            onClick={() => {
              if (!dirty || confirm(l.discard)) close(false);
            }}
          >
            <ArrowLeft className="rtl:rotate-180" size={17} />
          </button>
          <h1 className={pageTitleClass}>{l.edit}</h1>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="relative">
            <Globe2 size={15} className="pointer-events-none absolute start-3 top-3 text-muted" />
            <select
              className={inputSmClass + ' h-10 ps-9'}
              data-testid="forms-language"
              aria-label={t('common.language')}
              value={language}
              onChange={(e) => setLanguage(e.target.value as LocaleCode)}
            >
              {LOCALE_ORDER.map((code) => (
                <option key={code} value={code}>
                  {LOCALE_NAMES[code]}
                </option>
              ))}
            </select>
          </label>
          <button
            className={btnSecondary}
            aria-pressed={preview}
            data-testid="forms-preview"
            type="button"
            onClick={() => setPreview(!preview)}
          >
            {preview ? <Pencil size={16} /> : <Eye size={16} />}
            {preview ? t('common.edit') : l.preview}
          </button>
          <button
            className={btnPrimary}
            type="button"
            data-testid="forms-save"
            onClick={save}
            disabled={busy}
          >
            <Save size={16} />
            {t(busy ? 'common.saving' : 'common.save')}
          </button>
        </div>
      </header>
      {current && report && report.version > 0 && report.version !== current.version && (
        <p role="status" className="rounded-xl bg-surface-muted p-3 text-sm">
          {formLabels[locale].changed}{' '}
          <bdi dir="ltr">
            v{report.version} → v{current.version}
          </bdi>
        </p>
      )}
      {error && (
        <p role="alert" className={alertError + ' sticky top-20 z-10 bg-surface'}>
          {error}
        </p>
      )}
      <fieldset
        className="grid min-w-0 items-start gap-4 lg:grid-cols-[minmax(0,1fr)_19rem] xl:grid-cols-[12rem_minmax(0,1fr)_19rem]"
        disabled={busy}
      >
        <div className={sidebar + ' lg:col-span-2 xl:sticky xl:top-24 xl:col-span-1'}>
          <h2 className={cardTitleClass}>{l.add}</h2>
          <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-3 xl:grid-cols-1">
            {fieldTypes.map((type) => {
              const Icon = icons[type];
              return (
                <button
                  key={type}
                  data-testid={'forms-add-' + type}
                  type="button"
                  onClick={() => add(type)}
                  disabled={
                    fields.length >= 30 ||
                    (type === 'file' && fields.filter((f) => f.type === 'file').length >= 2)
                  }
                  className="flex min-w-0 items-center gap-2.5 rounded-lg border border-border px-2.5 py-2.5 text-start text-sm font-medium hover:border-primary/40 hover:bg-primary/5 disabled:opacity-40"
                >
                  <Icon className="shrink-0 text-primary" size={16} />
                  {l[type]}
                </button>
              );
            })}
          </div>
        </div>
        <div className="order-last min-w-0 lg:order-none">
          <Canvas
            key={preview ? 'preview' : 'edit'}
            language={language}
            draft={draft}
            move={move}
            active={active}
            preview={preview}
            pick={pick}
            remove={remove}
          />
        </div>
        <div className="min-w-0 space-y-4 lg:sticky lg:top-24">
          <div className={sidebar}>
            {selected && !preview ? (
              <>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className={cardTitleClass}>{l.field}</h2>
                  <button
                    type="button"
                    className="flex items-center gap-1.5 text-sm font-medium text-primary hover:underline"
                    data-testid="forms-settings"
                    onClick={() => pick('')}
                  >
                    <FolderCog size={16} />
                    {l.settings}
                  </button>
                </div>
                <FieldEditor
                  item={selected}
                  language={language}
                  fields={fields}
                  warn={warn}
                  change={(patch) =>
                    change({ fields: fields.map((f) => (f === selected ? { ...f, ...patch } : f)) })
                  }
                />
              </>
            ) : (
              <>
                <h2 className={cardTitleClass + ' flex items-center gap-2'}>
                  <Settings2 size={17} />
                  {l.settings}
                </h2>
                <Translation
                  test="forms-title"
                  language={language}
                  label={t('content.colTitle')}
                  value={draft.title}
                  change={(title) => change({ title })}
                />
                <label className="block">
                  <span className={labelClass}>{l.address}</span>
                  <span className="flex min-w-0 items-center gap-1.5 text-xs text-muted" dir="ltr">
                    <span className="shrink-0">/forms/</span>
                    <input
                      className={inputSmClass + ' min-w-0 flex-1'}
                      data-testid="forms-slug"
                      maxLength={63}
                      value={draft.slug}
                      onChange={(e) => change({ slug: e.target.value.toLowerCase() })}
                      placeholder="contact"
                      disabled={!!current}
                      spellCheck={false}
                    />
                  </span>
                </label>
                <Translation
                  language={language}
                  label={t('contentTypeEdit.description')}
                  value={draft.description}
                  change={(description) => change({ description })}
                  long
                />
                <Translation
                  test="forms-button"
                  language={language}
                  label={l.submit}
                  value={draft.submit_label}
                  change={(submit_label) => change({ submit_label })}
                />
              </>
            )}
            <label className="flex items-center gap-2 border-t border-border pt-4 text-sm font-semibold">
              <input
                type="checkbox"
                className={checkboxClass}
                data-testid="forms-published"
                checked={draft.published}
                onChange={(e) => change({ published: e.target.checked })}
              />
              {l.publish}
            </label>
          </div>
          <div className={sidebar}>
            <h2 className={cardTitleClass}>{l.notify}</h2>
            <div className="space-y-2">
              {channels.map((channel) => {
                const checked = draft.channels.includes(channel);
                const available = catalog.available_channels.includes(channel);
                return (
                  <label
                    key={channel}
                    title={available ? '' : l.unavailable}
                    className={
                      'flex items-center gap-2 text-sm ' + (!available ? 'text-muted' : '')
                    }
                  >
                    <input
                      type="checkbox"
                      className={checkboxClass}
                      disabled={!available && !checked}
                      checked={checked}
                      onChange={(e) =>
                        change({
                          channels: e.target.checked
                            ? [...draft.channels, channel]
                            : draft.channels.filter((c) => c !== channel),
                        })
                      }
                    />
                    {{ email: l.email, telegram: 'Telegram', crm: 'CRM' }[channel]}
                  </label>
                );
              })}
            </div>
            {catalog.available_channels.length < channels.length && (
              <p className="text-xs text-muted">{l.unavailable}</p>
            )}
          </div>
        </div>
      </fieldset>
    </div>
  );
}

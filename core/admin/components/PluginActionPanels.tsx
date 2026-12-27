'use client';

import { Fragment, useMemo, useState } from 'react';
import { Download, Sparkles } from 'lucide-react';
import type { FieldDefinition } from '@/lib/contentTypes';
import {
  applyTranslation,
  originalText,
  translationText,
  walkFields,
  type FieldValues,
} from '@/lib/fieldValues';
import { useI18n } from '@/lib/i18n';
import { actionLabel, callPluginAction, type PluginAction } from '@/lib/pluginActions';
import {
  listItems,
  parseTemplate,
  uiText,
  type ListItem,
  type PluginUi,
  type UiField,
} from '@/lib/pluginUi';
import { slugify } from '@/lib/slug';
import { copyLabel } from './media-library/ImagePalette';
import { usePluginActions } from './PluginActionButtons';
import {
  alertError,
  alertWarning,
  btnSmSecondary,
  inputClass,
  inputSmClass,
  labelClass,
} from './ui';

/** What the page offers a plugin window; a window only gets what its `send` names */
export interface PluginPanelContext {
  fields?: FieldDefinition[];
  values?: FieldValues;
  slug?: string;
  /** translation-editor: the original and the translation being edited */
  source?: FieldValues;
  draft?: FieldValues;
  /** Lets a `text` result with `apply` replace the chosen field */
  onApply?: (updated: FieldValues, path: string) => void;
}

type Props = PluginPanelContext & { placement: PluginAction['placement'] };

/** Windows of every plugin action at this placement that describes one in plugin.json */
export default function PluginActionPanels({ placement, ...context }: Props) {
  return usePluginActions(placement)
    .filter((action) => action.ui && available(action.ui, context))
    .map((action) => (
      <PluginActionPanel
        key={`${action.plugin}:${action.id}`}
        action={action}
        ui={action.ui as PluginUi}
        {...context}
      />
    ));
}

// Stable defaults: a fresh object on every render would look like an editor change
const NO_FIELDS: FieldDefinition[] = [];
const NO_VALUES: FieldValues = {};

function available(ui: PluginUi, { fields = NO_FIELDS }: PluginPanelContext) {
  return (ui.requires ?? []).every((need) =>
    fields.some((field) => field.name === need.field && (!need.type || field.type === need.type))
  );
}

function plainText(html: string) {
  // Parse in inert template content: preserve inline words and decode entities.
  const template = document.createElement('template');
  template.innerHTML = html;
  const content = template.content;
  content.querySelectorAll('script,style,noscript').forEach((node) => node.remove());
  content
    .querySelectorAll('p,div,li,blockquote,h1,h2,h3,h4,h5,h6,br,pre,td,th,hr')
    .forEach((node) => {
      node.before('\n');
      node.after('\n');
    });
  return (content.textContent ?? '').replace(/[ \t\u00a0]+/g, ' ');
}

/** Readable text by field path, without markup, links and addresses */
function plainTexts(fields: FieldDefinition[], values: FieldValues) {
  const texts: Record<string, string> = {};
  walkFields(fields, values, (field, value, path) => {
    if (typeof value !== 'string' || !['text', 'textarea', 'richtext'].includes(field.type)) return;
    if (/(^|_)(url|href|src)$/i.test(field.name)) return;
    const text = (field.type === 'richtext' ? plainText(value) : value).trim();
    if (!text || /^(?:[a-z][\w+.-]*:|\.{0,2}\/|www\.)\S+$/i.test(text)) return;
    texts[path] = text;
  });
  return texts;
}

const textMap = (fields: FieldDefinition[], values: FieldValues) =>
  Object.fromEntries(originalText(fields, values).map(({ path, text }) => [path, text]));

type Shown =
  | { type: 'copy'; value: string }
  | { type: 'text'; value: string; path?: string }
  | { type: 'list'; items: ListItem[]; more: boolean };

function PluginActionPanel({
  action,
  ui,
  fields = NO_FIELDS,
  values = NO_VALUES,
  slug = '',
  source,
  draft,
  onApply,
}: PluginPanelContext & { action: PluginAction; ui: PluginUi }) {
  const { t, locale } = useI18n();
  const id = `${action.plugin}-${action.id}`;
  const caption = actionLabel(action, locale);
  const formFields = ui.fields ?? [];
  const send = ui.send ?? {};
  const picksField = Object.values(send).includes('selected-text');
  const result = ui.result;

  const [form, setForm] = useState<Record<string, string | boolean>>(() =>
    Object.fromEntries(
      formFields.map((field) => [
        field.name,
        field.type === 'checkbox' ? field.default === true : String(field.default ?? ''),
      ])
    )
  );
  const [choice, setChoice] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [copied, setCopied] = useState(false);
  const [shown, setShown] = useState<{
    values: FieldValues;
    source?: FieldValues;
    draft?: FieldValues;
    result: Shown;
  } | null>(null);

  const text = useMemo(
    () => (picksField ? translationText(fields, values) : {}),
    [picksField, fields, values]
  );
  const options = useMemo(
    () =>
      picksField ? originalText(fields, values).filter((item) => text[item.path]?.trim()) : [],
    [picksField, fields, values, text]
  );
  const path = options.some((item) => item.path === choice) ? choice : options[0]?.path;
  const parts = useMemo(
    () => (result?.type === 'list' ? parseTemplate(result.item) : []),
    [result]
  );

  // Every editor change replaces the root object. Never show or apply a stale answer.
  const stale =
    !!shown && (shown.values !== values || shown.source !== source || shown.draft !== draft);
  const staleField = shown?.result.type === 'text' && (stale || shown.result.path !== path);
  const current = shown && (!stale || shown.result.type !== 'list') ? shown.result : null;

  const reset = () => {
    setShown(null);
    setError('');
    setCopied(false);
  };
  const failed = (message?: string | null) => setError(message || t('pluginActions.failed'));

  const fieldLabels = () => {
    const labels = new Map<string, string>();
    walkFields(fields, source ?? values, (_field, _value, fieldPath, label) => {
      labels.set(fieldPath, label);
    });
    return labels;
  };

  const payload = () => {
    const body: Record<string, unknown> = {};
    for (const field of formFields) {
      const value = form[field.name];
      body[field.name] = field.type === 'number' && value !== '' ? Number(value) : value;
    }
    for (const [key, from] of Object.entries(send)) {
      if (from.startsWith('field:')) {
        const value = values[from.slice(6)];
        body[key] = typeof value === 'string' ? value : '';
      } else if (from === 'values') body[key] = values;
      else if (from === 'slug') body[key] = slug;
      else if (from === 'texts') body[key] = translationText(fields, values);
      else if (from === 'plain-texts') body[key] = plainTexts(fields, values);
      else if (from === 'source-texts') body[key] = textMap(fields, source ?? {});
      else if (from === 'draft-texts') body[key] = textMap(fields, draft ?? {});
      else if (from === 'selected-text') body[key] = path ? text[path] : '';
    }
    return body;
  };

  const run = async () => {
    if (busy || (picksField && !path)) return;
    setBusy(true);
    reset();
    try {
      const response = await callPluginAction(action, payload());
      if (!response.ok) return failed(response.message);
      if (!result) return;
      const value = response.data[result.key];
      const snapshot = { values, source, draft };
      if (result.type === 'list') {
        const items = listItems(value, parts, fieldLabels());
        const more = result.more ? response.data[result.more.key] : false;
        if (!items || typeof (more ?? false) !== 'boolean') return failed();
        setShown({ ...snapshot, result: { type: 'list', items, more: more === true } });
        return;
      }
      if (typeof value !== 'string' || !value.trim()) return failed();
      if (result.type === 'download') {
        const link = document.createElement('a');
        link.href = URL.createObjectURL(
          new Blob([value], { type: (result.mime || 'text/plain') + ';charset=utf-8' })
        );
        link.download = (slugify(slug).slice(0, 200) || action.plugin) + '.' + result.extension;
        setTimeout(() => URL.revokeObjectURL(link.href), 1000);
        link.click();
      } else if (result.type === 'copy') {
        if (result.format === 'url' && !/^https?:\/\//i.test(value)) return failed();
        setShown({ ...snapshot, result: { type: 'copy', value } });
      } else setShown({ ...snapshot, result: { type: 'text', value, path } });
    } catch {
      failed();
    } finally {
      setBusy(false);
    }
  };

  const copy = async (value: string) => {
    setBusy(true);
    setCopied(false);
    setError('');
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
    } catch {
      failed();
    } finally {
      setBusy(false);
    }
  };

  const apply = () => {
    if (!onApply || shown?.result.type !== 'text' || staleField || !shown.result.path) return;
    onApply(
      applyTranslation(fields, values, { [shown.result.path]: shown.result.value }),
      shown.result.path
    );
    reset();
  };

  const control = (field: UiField, className: string) => {
    const common = {
      id: `${id}-${field.name}`,
      form: '',
      disabled: busy,
      onChange: (
        event: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>
      ) => {
        const target = event.target;
        setForm({
          ...form,
          [field.name]:
            target instanceof HTMLInputElement && target.type === 'checkbox'
              ? target.checked
              : target.value,
        });
        reset();
      },
    };
    if (field.type === 'select')
      return (
        <select {...common} className={className} value={String(form[field.name] ?? '')}>
          {(field.options ?? []).map((option) => (
            <option key={option.value} value={option.value}>
              {uiText(option.label, locale, option.value)}
            </option>
          ))}
        </select>
      );
    if (field.type === 'checkbox')
      return <input {...common} type="checkbox" checked={form[field.name] === true} />;
    if (field.type === 'textarea')
      return (
        <textarea
          {...common}
          rows={3}
          className={className}
          dir="auto"
          placeholder={field.placeholder}
          maxLength={field.maxLength}
          value={String(form[field.name] ?? '')}
        />
      );
    return (
      <input
        {...common}
        type={field.type === 'number' ? 'number' : 'text'}
        className={className}
        dir={field.type === 'url' ? 'ltr' : 'auto'}
        autoComplete="off"
        placeholder={field.placeholder}
        maxLength={field.maxLength}
        value={String(form[field.name] ?? '')}
      />
    );
  };

  const alert = error && (
    <span role="alert" className="text-sm text-danger">
      {error}
    </span>
  );

  const output = (
    <>
      {current?.type === 'copy' && result?.type === 'copy' && (
        <>
          <input
            form=""
            className={inputSmClass}
            aria-label={uiText(result.label, locale, caption)}
            dir="ltr"
            readOnly
            value={current.value}
            onFocus={(event) => event.target.select()}
          />
          <button
            type="button"
            className={btnSmSecondary}
            disabled={busy}
            onClick={() => copy(current.value)}
          >
            {result.format === 'url' ? t('media.copyUrl') : copyLabel[locale]}
          </button>
        </>
      )}
      {copied && <span role="status">{t('apiKeys.copied')}</span>}
    </>
  );

  const list = current?.type === 'list' && result?.type === 'list' && (
    <div role="status" className="break-words text-sm">
      {current.items.length ? uiText(result.heading, locale) : uiText(result.empty, locale)}
      <ul>
        {current.items.map((item, index) => (
          <li key={index} className="[overflow-wrap:anywhere]">
            {parts.map((part, at) => {
              const node =
                part.kind === 'text' ? (
                  part.text
                ) : part.field ? (
                  <span title={item[part.name]}>{fieldLabels().get(item[part.name])}</span>
                ) : (
                  <bdi>{item[part.name]}</bdi>
                );
              return part.strong ? (
                <strong key={at}>{node}</strong>
              ) : (
                <Fragment key={at}>{node}</Fragment>
              );
            })}
          </li>
        ))}
      </ul>
      {current.more && result.more && uiText(result.more.text, locale)}
    </div>
  );

  const submitCaption = busy ? t('pluginActions.working') : uiText(ui.submit, locale, caption);

  // A window that works on one chosen text field: picker, form, preview, optional apply
  if (picksField) {
    const preview = current?.type === 'text' ? current : null;
    const canApply = result?.type === 'text' && result.apply === true && !!onApply;
    return (
      <fieldset className="rounded-lg border border-border p-4 space-y-4">
        <legend className="text-sm font-medium text-foreground px-1">
          {uiText(ui.title, locale, caption)}
        </legend>
        <div className="flex flex-wrap items-end gap-3">
          <label className="min-w-0 basis-52 grow">
            <span className={labelClass}>{t('assistant.field')}</span>
            <select
              id={`${id}-field`}
              value={path ?? ''}
              disabled={busy || !path}
              className={inputClass}
              onChange={(event) => {
                setChoice(event.target.value);
                reset();
              }}
            >
              {options.map((item) => (
                <option key={item.path} value={item.path}>
                  {item.label}
                </option>
              ))}
            </select>
          </label>
          {formFields.map((field) => (
            <label key={field.name} className="basis-44">
              <span className={labelClass}>{uiText(field.label, locale, field.name)}</span>
              {control(field, inputClass)}
            </label>
          ))}
          <button
            type="button"
            disabled={busy || !path}
            data-testid={`${id}-request`}
            title={action.plugin_label}
            className={btnSmSecondary}
            onClick={run}
          >
            <Sparkles className="w-4 h-4 text-primary" />
            {submitCaption}
          </button>
        </div>
        {!path && <p className="text-sm text-muted">{t('assistant.noText')}</p>}
        {error && (
          <p role="alert" className={alertError}>
            {error}
          </p>
        )}
        {preview && (
          <>
            <div>
              <label htmlFor={`${id}-preview`} className={labelClass}>
                {uiText(result?.type === 'text' ? result.label : undefined, locale) ||
                  t('assistant.suggestion')}
              </label>
              <textarea
                id={`${id}-preview`}
                rows={4}
                readOnly
                value={preview.value}
                className={inputClass}
              />
            </div>
            {staleField && (
              <p data-testid={`${id}-stale`} role="alert" className={alertWarning}>
                {t('assistant.stale')}
              </p>
            )}
            <div className="flex justify-end gap-3">
              <button type="button" onClick={reset} className={btnSmSecondary}>
                {t('common.cancel')}
              </button>
              {canApply && (
                <button
                  type="button"
                  data-testid={`${id}-apply`}
                  onClick={apply}
                  disabled={staleField}
                  className={btnSmSecondary}
                >
                  {t('assistant.apply')}
                </button>
              )}
            </div>
          </>
        )}
        {(current?.type === 'copy' || copied) && (
          <div className="flex flex-wrap items-center gap-2">{output}</div>
        )}
        {list}
      </fieldset>
    );
  }

  // A window with its own form opens on demand
  if (formFields.length)
    return (
      <details className="mt-4 border-t border-border pt-3">
        <summary className="cursor-pointer text-sm font-semibold">
          {uiText(ui.title, locale, caption)}
        </summary>
        <fieldset disabled={busy} className="mt-3 grid min-w-0 gap-3 sm:grid-cols-2">
          {formFields.map((field) => (
            <label key={field.name} className={field.wide ? 'sm:col-span-2' : ''}>
              <span className="block text-sm">{uiText(field.label, locale, field.name)}</span>
              {control(field, inputSmClass)}
            </label>
          ))}
          <div className="flex flex-wrap items-center gap-2 sm:col-span-2">
            <button type="button" className={btnSmSecondary} onClick={run}>
              {submitCaption}
            </button>
            {output}
            {current?.type === 'text' && (
              <textarea readOnly rows={4} className={inputSmClass} value={current.value} />
            )}
            {alert}
          </div>
          {list}
        </fieldset>
      </details>
    );

  // No form: one button, the answer shown next to it
  return (
    <section aria-label={caption} className="space-y-2 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <button type="button" disabled={busy} className={btnSmSecondary} onClick={run}>
          {result?.type === 'download' && <Download className="w-4 h-4" aria-hidden />}
          {submitCaption}
        </button>
        {output}
        {alert}
      </div>
      {current?.type === 'text' && (
        <textarea readOnly rows={4} className={inputClass} value={current.value} />
      )}
      {list}
    </section>
  );
}

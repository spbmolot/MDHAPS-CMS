'use client';

import { useEffect, useState } from 'react';
import { choose, initialChoices, visibleFields } from '../../../../packages/forms/schema';
import { copy } from '../../../../packages/forms/copy';
import { ChevronDown, ChevronUp, GitBranch, GripVertical, Trash2, ArrowRight } from 'lucide-react';
import { useI18n, type LocaleCode } from '@/lib/i18n';
import { btnPrimary, cardClass, checkboxClass, inputSmClass, labelClass } from '@/components/ui';
import { labels } from './labels';
import { icons } from './FieldEditor';
import { api, localized, type Field, type FormInput, type Option } from './types';

type Props = {
  draft: FormInput;
  language: LocaleCode;
  active: string;
  pick: (key: string) => void;
  remove: (field: Field) => void;
  move: (from: number, to: number) => void;
  preview: boolean;
};

export function Canvas({ draft, language, active, pick, remove, move, preview }: Props) {
  const { t, locale } = useI18n();
  const l = labels[locale];
  const [values, respond] = useState(() => initialChoices(draft.fields, {}));
  const [options, setOptions] = useState<{ service: Option[]; specialist: Option[] }>();
  const [failed, setFailed] = useState(false);
  const dynamic = draft.fields.some((f) => f.type === 'service' || f.type === 'specialist');
  useEffect(() => {
    if (!preview || !dynamic) return;
    const ctrl = new AbortController();
    setFailed(false);
    setOptions(undefined);
    api<{ service: Option[]; specialist: Option[] }>('/api/forms/options?locale=' + language, {
      signal: ctrl.signal,
    })
      .then((rows) => {
        if (!ctrl.signal.aborted) setOptions(rows);
      })
      .catch(() => {
        if (!ctrl.signal.aborted) setFailed(true);
      });
    return () => ctrl.abort();
  }, [dynamic, language, preview]);
  const [from, setFrom] = useState<number>();
  const [over, setOver] = useState<number>();
  const fields = draft.fields.map((field) =>
    options && (field.type === 'service' || field.type === 'specialist')
      ? { ...field, options: options[field.type] }
      : field
  );
  const visible = visibleFields(fields, values);
  const description = localized(draft.description, language);
  const title = localized(draft.title, language);
  const dir = language === 'ar' ? 'rtl' : 'ltr';
  return (
    <div
      data-testid="forms-canvas"
      className={cardClass + ' min-w-0 overflow-hidden border-t-[3px] border-t-primary p-4 sm:p-6'}
    >
      <div dir={dir} lang={language} className="mb-5 px-2">
        <h2 className="break-words text-xl font-bold leading-tight tracking-tight [overflow-wrap:anywhere]">
          {title || t('content.colTitle')}
        </h2>
        {description && (
          <p className="mt-2 whitespace-pre-line text-sm text-muted [overflow-wrap:anywhere]">
            {description}
          </p>
        )}
      </div>
      <div className={preview ? 'space-y-4' : 'space-y-1'}>
        {preview && failed && (
          <p className="text-sm text-danger" role="alert">
            {l.failedAction}
          </p>
        )}
        {fields.map((item, i) => {
          const { key, condition, type } = item;
          const Icon = icons[type];
          const parent = fields.find((f) => f.key === condition?.field);
          const name = localized(item.label, language);
          const prompt = (
            <span className="break-words [overflow-wrap:anywhere]">
              {name || l[type]} {item.required && <span className="text-danger">*</span>}
            </span>
          );
          const update = (v: string) => respond((prev) => choose(fields, prev, item, v));
          if (preview) {
            if (!visible.includes(item)) return null;
            return (
              <label key={key} className="block px-2" dir={dir} lang={language}>
                {type === 'checkbox' ? (
                  <span className="flex items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={values[key] === 'true'}
                      className={checkboxClass}
                      onChange={(e) => update(String(e.target.checked))}
                    />
                    {prompt}
                  </span>
                ) : (
                  <>
                    <span className={labelClass}>{prompt}</span>
                    {type === 'textarea' ? (
                      <textarea className={inputSmClass} />
                    ) : type === 'select' || type === 'service' || type === 'specialist' ? (
                      <select
                        data-testid={'forms-preview-' + key}
                        className={inputSmClass}
                        value={values[key] || ''}
                        onChange={(e) => update(e.target.value)}
                        disabled={!item.options.length}
                      >
                        <option value="">
                          {item.options.length
                            ? copy[language].select
                            : options
                              ? copy[language].empty
                              : t('common.loading')}
                        </option>
                        {item.options.map((o) => (
                          <option key={o.value} value={o.value}>
                            {localized(o.label, language)}
                          </option>
                        ))}
                      </select>
                    ) : type === 'file' ? (
                      <span className="flex items-center gap-2 rounded-lg border border-dashed border-border-strong p-3 text-sm text-muted">
                        <Icon size={16} />
                        {labels[language].fileHint}
                      </span>
                    ) : (
                      <input className={inputSmClass} type={type} />
                    )}
                  </>
                )}
              </label>
            );
          }
          const selected = active === key;
          const dependent =
            condition &&
            parent &&
            (parent.type === 'checkbox'
              ? condition.value === 'true'
                ? l.checked
                : l.unchecked
              : localized(
                  parent.options.find((o) => o.value === condition.value)?.label || {},
                  language
                ));
          return (
            <div
              className={
                'group flex items-center gap-1 rounded-xl border p-2 transition-colors ' +
                (over === i
                  ? 'border-primary border-t-2'
                  : selected
                    ? 'border-primary/50 bg-primary/5'
                    : 'border-transparent hover:bg-surface-muted')
              }
              key={key}
              data-testid={'forms-row-' + key}
              onDragOver={(e) => {
                if (from !== undefined) {
                  e.preventDefault();
                  setOver(i);
                }
              }}
              onDrop={(e) => {
                e.preventDefault();
                if (from !== undefined) move(from, i);
                setOver(undefined);
                setFrom(undefined);
              }}
            >
              <span
                draggable
                className="cursor-grab p-1 text-muted active:cursor-grabbing"
                onDragStart={(e) => {
                  e.dataTransfer.effectAllowed = 'move';
                  e.dataTransfer.setData('text/plain', key);
                  setFrom(i);
                }}
                onDragEnd={() => {
                  setFrom(undefined);
                  setOver(undefined);
                }}
              >
                <GripVertical size={16} />
              </span>
              <button
                type="button"
                onClick={() => pick(key)}
                aria-pressed={selected}
                className="min-w-0 flex-1 space-y-1.5 text-start"
              >
                <span className="block text-sm font-semibold" dir={dir}>
                  {prompt}
                </span>
                {condition && parent && (
                  <span className="flex items-center gap-1 break-words text-xs text-primary [overflow-wrap:anywhere]">
                    <GitBranch size={13} className="shrink-0" />
                    {localized(parent.label, language)} = {dependent}
                  </span>
                )}
                <span
                  className={
                    'flex items-center gap-2 text-xs text-muted ' +
                    (type === 'checkbox'
                      ? ''
                      : 'rounded-lg border border-border bg-surface px-2.5 py-2')
                  }
                >
                  <Icon className="shrink-0" size={15} />
                  {l[type]}
                  {['select', 'service', 'specialist'].includes(type) && (
                    <ChevronDown size={14} className="ms-auto" />
                  )}
                </span>
              </button>
              <div className="flex shrink-0 flex-col">
                {(
                  [
                    [-1, ChevronUp, t('contentTypeEdit.moveUp')],
                    [1, ChevronDown, t('contentTypeEdit.moveDown')],
                    [0, Trash2, t('common.delete')],
                  ] as const
                ).map(([offset, Glyph, text]) => (
                  <button
                    type="button"
                    key={offset}
                    className={
                      'rounded-md p-1.5 text-muted disabled:opacity-25 ' +
                      (offset ? 'hover:text-primary' : 'hover:text-danger')
                    }
                    disabled={i + offset < 0 || i + offset >= fields.length}
                    aria-label={text + ' · ' + name}
                    title={text}
                    onClick={() => (offset ? move(i, i + offset) : remove(item))}
                  >
                    <Glyph size={14} />
                  </button>
                ))}
              </div>
            </div>
          );
        })}
        {!fields.length && (
          <p className="rounded-xl border border-dashed border-border-strong p-8 text-center text-sm text-muted">
            {t('contentTypeEdit.noFields')}
          </p>
        )}
      </div>
      <div className="mt-5 px-2" dir={dir}>
        {preview && (
          <label className="mb-4 flex items-start gap-2 text-sm" lang={language}>
            <input className={checkboxClass + ' mt-0.5 shrink-0'} type="checkbox" />
            <span>
              {copy[language].consent} <span className="text-danger">*</span>
            </span>
          </label>
        )}
        <span
          className={
            btnPrimary + ' pointer-events-none max-w-full break-words [overflow-wrap:anywhere]'
          }
        >
          {localized(draft.submit_label, language)}{' '}
          <ArrowRight size={16} className="shrink-0 rtl:rotate-180" />
        </span>
      </div>
    </div>
  );
}

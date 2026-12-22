'use client';

import {
  Plus,
  Trash2,
  Type,
  SquareCheck,
  Layers3,
  Mail,
  Paperclip,
  Phone,
  AlignLeft,
  ListFilter,
  UserRound,
} from 'lucide-react';
import { useI18n, type LocaleCode } from '@/lib/i18n';
import { btnSmSecondary, checkboxClass, inputSmClass, labelClass } from '@/components/ui';
import { localized, localizedChange, type Text, type Field } from './types';
import { labels } from './labels';

export const icons = {
  text: Type,
  email: Mail,
  tel: Phone,
  textarea: AlignLeft,
  checkbox: SquareCheck,
  select: ListFilter,
  service: Layers3,
  specialist: UserRound,
  file: Paperclip,
};

export function Translation({
  label,
  value,
  language,
  change,
  long,
  test,
}: {
  label: string;
  value: Text;
  language: LocaleCode;
  change: (text: Text) => void;
  long?: boolean;
  test?: string;
}) {
  const props = {
    'data-testid': test,
    className: inputSmClass,
    value: value[language] || '',
    dir: 'auto',
    lang: language,
    placeholder: localized(value, language),
  };
  return (
    <label className="block min-w-0">
      <span className={labelClass + ' flex flex-wrap items-center justify-between gap-1'}>
        {label}
        <span className="text-[10px] uppercase tracking-wide text-muted">{language}</span>
      </span>
      {long ? (
        <textarea
          rows={3}
          {...props}
          maxLength={2000}
          onChange={(e) => change(localizedChange(value, language, e.target.value))}
        />
      ) : (
        <input
          {...props}
          maxLength={200}
          onChange={(e) => change(localizedChange(value, language, e.target.value))}
        />
      )}
    </label>
  );
}

type EditorProps = {
  language: LocaleCode;
  item: Field;
  fields: Field[];
  change: (patch: Partial<Field>) => void;
  warn: (text: string) => void;
};
export function FieldEditor({ language, item, fields, change, warn }: EditorProps) {
  const { locale, t } = useI18n();
  const l = labels[locale];
  const earlier = fields
    .slice(0, fields.indexOf(item))
    .filter((field) => field.type === 'select' || field.type === 'checkbox');
  const driver = earlier.find((p) => p.key === item.condition?.field);
  const condition = item.condition;
  function addOption() {
    let i = item.options.length + 1;
    while (item.options.some((o) => o.value === 'option_' + i)) i++;
    change({
      options: [
        ...item.options,
        { label: { [language]: labels[language].option + ' ' + i }, value: 'option_' + i },
      ],
    });
  }
  return (
    <div className="space-y-4" data-testid="forms-field-editor">
      <Translation
        label={t('contentTypeEdit.fieldLabel')}
        value={item.label}
        language={language}
        change={(label) => change({ label })}
        test="forms-field-label"
      />
      <label className="flex items-center gap-2 text-sm">
        <input
          type="checkbox"
          data-testid="forms-field-required"
          className={checkboxClass}
          checked={item.required}
          onChange={(e) => change({ required: e.target.checked })}
        />
        {l.required}
      </label>
      {item.type === 'select' && (
        <div className="space-y-3 border-t border-border pt-3">
          {item.options.map((option, index) => (
            <div key={option.value} className="flex items-end gap-2">
              <div className="min-w-0 flex-1">
                <Translation
                  label={l.option + ' ' + (index + 1)}
                  language={language}
                  value={option.label}
                  test={'forms-option-' + index}
                  change={(label) =>
                    change({
                      options: item.options.map((o) => (o === option ? { ...o, label } : o)),
                    })
                  }
                />
              </div>
              <button
                type="button"
                className="rounded-lg p-2 text-muted hover:bg-danger/10 hover:text-danger disabled:opacity-30"
                disabled={item.options.length < 2}
                aria-label={t('common.delete') + ' ' + localized(option.label, language)}
                onClick={() => {
                  if (
                    fields.some(
                      (f) => f.condition?.field === item.key && f.condition.value === option.value
                    )
                  )
                    return warn(l.remove);
                  change({ options: item.options.filter((o) => o !== option) });
                }}
              >
                <Trash2 size={16} />
              </button>
            </div>
          ))}
          <button
            type="button"
            className={btnSmSecondary}
            onClick={addOption}
            disabled={item.options.length >= 100}
          >
            <Plus size={14} />
            {l.option}
          </button>
        </div>
      )}
      <label className="block">
        <span className={labelClass}>{l.condition}</span>
        <select
          data-testid="forms-condition"
          className={inputSmClass}
          value={condition?.field || ''}
          onChange={(e) => {
            const parent = earlier.find((p) => p.key === e.target.value);
            change({
              condition: parent
                ? {
                    field: parent.key,
                    value: parent.type === 'checkbox' ? 'true' : parent.options[0].value,
                  }
                : null,
            });
          }}
        >
          <option value="">{l.always}</option>
          {earlier.map((p) => (
            <option key={p.key} value={p.key}>
              {localized(p.label, language)} · {p.key}
            </option>
          ))}
        </select>
      </label>
      {driver && condition && (
        <select
          aria-label={l.option}
          data-testid="forms-condition-value"
          className={inputSmClass}
          value={condition.value}
          onChange={(e) => change({ condition: { field: condition.field, value: e.target.value } })}
        >
          {driver.type === 'checkbox' ? (
            <>
              <option value="true">{l.checked}</option>
              <option value="false">{l.unchecked}</option>
            </>
          ) : (
            driver.options.map((o) => (
              <option key={o.value} value={o.value}>
                {localized(o.label, language)}
              </option>
            ))
          )}
        </select>
      )}
      <code className="block break-all text-xs text-muted" dir="ltr">
        {item.key}
      </code>
    </div>
  );
}

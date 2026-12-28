'use client';
import { useState } from 'react';
import { RotateCcw, Check } from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import { btnPrimary, btnSecondary, inputSmClass } from '@/components/ui';
import { dimensions, type GlobalStyles } from '../../../../packages/visual/global';
import { visualLabels } from './labels';
import { layoutLabels } from './layoutLabels';

export type SaveState = 'error' | 'saved' | 'saving' | 'conflict' | undefined;

export default function GlobalDesign({
  styles,
  update,
  save,
  state,
  dirty,
  revert,
}: {
  styles: GlobalStyles;
  update: (styles: GlobalStyles) => void;
  state: SaveState;
  save: () => void;
  dirty: boolean;
  revert: () => void;
}) {
  const { locale, t } = useI18n();
  const l = visualLabels[locale];
  const g = layoutLabels[locale];
  const labels = { ...l, ...g, headingSize: t('content.colTitle') };
  const [input, setInput] = useState<{ key: string; text: string }>();
  function change<K extends keyof GlobalStyles>(key: K, value: GlobalStyles[K]) {
    const next = { ...styles };
    if (value === undefined) delete next[key];
    else next[key] = value;
    update(next);
  }
  function clear(key: keyof GlobalStyles) {
    return (
      <button
        type="button"
        className="rounded-lg p-1.5 text-muted hover:bg-surface-muted disabled:invisible"
        aria-label={l.reset + ' · ' + labels[key]}
        disabled={styles[key] === undefined}
        onClick={() => change(key, undefined)}
      >
        <RotateCcw size={14} aria-hidden />
      </button>
    );
  }
  const row = 'flex min-w-0 items-center gap-1.5 text-sm';
  const defaults = { color: '#132630', background: '#fdfcfa', accent: '#19bdd0' };
  return (
    <fieldset disabled={state === 'saving'} className="min-w-0 space-y-4">
      <p className="rounded-xl bg-surface-muted p-3 text-xs leading-relaxed text-muted">
        {g.globalInfo}
      </p>
      {(['background', 'color', 'accent'] as const).map((key) => (
        <div className={row} key={key}>
          <label className="flex-1" htmlFor={'project-' + key}>
            {labels[key]}
          </label>
          <input
            type="color"
            id={'project-' + key}
            className="size-8 cursor-pointer bg-transparent"
            value={styles[key] ?? defaults[key]}
            onChange={(e) => change(key, e.target.value)}
          />
          <input
            data-testid={'project-' + key}
            aria-label={labels[key] + ' · HEX'}
            dir="ltr"
            className={inputSmClass + ' !w-24 font-mono uppercase aria-invalid:text-danger'}
            placeholder={l.theme}
            value={input?.key === key ? input.text : (styles[key] ?? '')}
            onBlur={() => setInput(undefined)}
            aria-invalid={
              input?.key === key && !!input.text && !/^#?[0-9a-f]{6}$/i.test(input.text)
            }
            onChange={(e) => {
              const text = e.target.value.trim();
              setInput({ key, text });
              if (!text) change(key, undefined);
              else if (/^#?[0-9a-f]{6}$/i.test(text)) change(key, '#' + text.replace(/^#/, ''));
            }}
          />
          {clear(key)}
        </div>
      ))}
      {(['font', 'headingFont'] as const).map((key) => (
        <div key={key} className={row}>
          <label className="flex-1" htmlFor={'project-' + key}>
            {labels[key]}
          </label>
          <select
            className={inputSmClass + ' !w-36'}
            id={'project-' + key}
            data-testid={'project-' + key}
            value={styles[key] ?? ''}
            onChange={(e) => change(key, (e.target.value || undefined) as GlobalStyles['font'])}
          >
            <option value="">{l.theme}</option>
            <option value="sans">System UI</option>
            <option value="serif">Georgia</option>
            <option value="mono">Monospace</option>
          </select>
          {clear(key)}
        </div>
      ))}
      {(Object.keys(dimensions) as (keyof typeof dimensions)[]).map((key) => {
        const [min, max] = dimensions[key];
        return (
          <div key={key} className={row}>
            <label className="flex-1" htmlFor={'project-' + key}>
              {labels[key]}
            </label>
            <input
              id={'project-' + key}
              data-testid={'project-' + key}
              type="number"
              min={min}
              max={max}
              className={inputSmClass + ' !w-24'}
              dir="ltr"
              placeholder={l.theme}
              value={input?.key === key ? input.text : (styles[key] ?? '')}
              onBlur={() => setInput(undefined)}
              onChange={(e) => {
                const n = e.target.valueAsNumber;
                setInput({ key, text: e.target.value });
                if (!e.target.value) change(key, undefined);
                else if (Number.isInteger(n) && n >= min && n <= max) change(key, n);
              }}
            />
            <span className="text-xs text-muted">px</span>
            {clear(key)}
          </div>
        );
      })}
      <button
        type="button"
        data-testid="project-reset"
        className="text-sm text-muted hover:text-primary"
        onClick={() => update({})}
      >
        {l.resetAll}
      </button>
      <div className="sticky bottom-0 space-y-2 border-t border-border bg-surface py-3">
        {state && state !== 'saving' && (
          <p
            role="status"
            className={'text-sm ' + (state === 'saved' ? 'text-success' : 'text-danger')}
          >
            {g[state]}
          </p>
        )}
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            className={btnPrimary}
            disabled={!dirty}
            data-testid="project-save"
            onClick={save}
          >
            <Check size={15} aria-hidden />
            {t('common.save')}
          </button>
          <button
            type="button"
            className={btnSecondary}
            disabled={!dirty}
            data-testid="project-revert"
            onClick={revert}
          >
            {t('editor.undo')}
          </button>
        </div>
      </div>
    </fieldset>
  );
}

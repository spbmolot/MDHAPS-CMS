'use client';

import { AlignCenter, AlignLeft, AlignRight, RotateCcw } from 'lucide-react';
import { useState } from 'react';
import { isBlockDesign, isDesignImage, type BlockDesign } from '../../../../packages/visual/design';
import MediaPicker from '@/components/MediaPicker';
import { inputSmClass } from '@/components/ui';
import { useI18n } from '@/lib/i18n';
import { visualLabels } from './labels';

const row = 'flex min-w-0 items-center justify-between gap-2 text-sm';
const heading = 'mb-3 text-xs font-semibold uppercase tracking-wide text-muted';
const reset =
  'rounded-md p-1.5 text-muted hover:bg-surface-muted hover:text-primary disabled:invisible';

export default function Design({
  value,
  update,
  rtl,
}: {
  value: unknown;
  update: (value: BlockDesign, key: string) => void;
  rtl: boolean;
}) {
  const { locale, t } = useI18n();
  const l = visualLabels[locale];
  const design = isBlockDesign(value) ? value : {};
  const [invalidImage, setInvalidImage] = useState(false);
  // A leading digit may be below the minimum while the user types a size.
  // Keep it in the input only, never in history or in the persisted design.
  const [partial, setPartial] = useState<{ key: string; text: string }>();
  function change<K extends keyof BlockDesign>(key: K, v: BlockDesign[K]) {
    const next = { ...design };
    if (v === undefined) delete next[key];
    else next[key] = v;
    update(next, key);
  }
  function clear(key: keyof BlockDesign, label: string) {
    const name = l.reset + ' · ' + label;
    return (
      <button
        type="button"
        className={reset}
        title={name}
        aria-label={name}
        disabled={design[key] === undefined}
        onClick={() => change(key, undefined)}
      >
        <RotateCcw size={14} aria-hidden />
      </button>
    );
  }
  function dimension(
    key: 'padX' | 'padY' | 'size' | 'headingSize',
    label: string,
    min: number,
    max: number,
    start: number
  ) {
    const n = design[key];
    return (
      <div className="space-y-1.5" key={key}>
        <div className={row}>
          <label htmlFor={'visual-' + key} className="flex-1">
            {label}
          </label>
          <input
            id={'visual-' + key}
            data-testid={'visual-' + key}
            type="number"
            dir="ltr"
            className="w-[76px] rounded-md border border-border bg-surface px-2 py-1 text-end text-xs tabular-nums"
            placeholder="—"
            min={min}
            max={max}
            value={partial?.key === key ? partial.text : (n ?? '')}
            onBlur={() => setPartial(undefined)}
            onChange={(e) => {
              const v = e.target.valueAsNumber;
              if (Number.isFinite(v) && (v < min || v > max || !Number.isInteger(v))) {
                setPartial({ key, text: e.target.value });
              } else {
                setPartial(undefined);
                change(key, Number.isFinite(v) ? v : undefined);
              }
            }}
          />
          <span className="text-xs text-muted">px</span>
          {clear(key, label)}
        </div>
        <input
          className="block h-3 w-full cursor-pointer accent-primary"
          type="range"
          aria-label={label + ' · px'}
          min={min}
          max={max}
          value={n ?? start}
          onChange={(e) => change(key, e.target.valueAsNumber)}
        />
      </div>
    );
  }
  function swatch(key: 'color' | 'background', label: string, fallback: string) {
    const current = design[key];
    return (
      <div className={row}>
        <label className="flex-1" htmlFor={'visual-' + key}>
          {label}
        </label>
        <label
          className="flex cursor-pointer items-center gap-2 rounded-lg border border-border px-2 py-1.5 text-xs"
          dir="ltr"
        >
          <input
            type="color"
            id={'visual-' + key}
            aria-label={label}
            data-testid={'visual-' + key}
            className="h-6 w-6 cursor-pointer bg-transparent"
            value={current ?? fallback}
            onChange={(e) => change(key, e.target.value)}
          />
          <span className="min-w-16 text-center font-mono">
            {current?.toUpperCase() ?? l.theme}
          </span>
        </label>
        {clear(key, label)}
      </div>
    );
  }
  return (
    <div className="space-y-5" data-testid="visual-inspector">
      <section className="space-y-3">
        <h3 className={heading}>{l.spaces}</h3>
        {dimension('padY', l.padY, 0, 160, 0)}
        {dimension('padX', l.padX, 0, 120, 0)}
      </section>
      <section className="space-y-3 border-t border-border pt-4">
        {swatch('color', l.color, '#132630')}
        {swatch('background', l.background, '#eff4f5')}
        <label className="block text-sm" htmlFor="visual-image">
          {l.image}
        </label>
        <MediaPicker
          id="visual-image"
          kind="image"
          inputClass={inputSmClass}
          libraryOnly
          value={design.backgroundImage ?? ''}
          onChange={(url) => {
            setInvalidImage(!!url && !isDesignImage(url));
            if (!url || isDesignImage(url)) change('backgroundImage', url || undefined);
          }}
        />
        {invalidImage && (
          <p role="alert" className="text-sm text-danger">
            {l.uploads}
          </p>
        )}
      </section>
      <section className="space-y-3 border-t border-border pt-4">
        <h3 className={heading}>{l.type}</h3>
        <div className="flex gap-1.5">
          {(['start', 'center', 'end'] as const).map((align) => {
            const left = (align === 'start') !== rtl;
            const Icon = align === 'center' ? AlignCenter : left ? AlignLeft : AlignRight;
            const label =
              align === 'center'
                ? t('editor.alignCenter')
                : left
                  ? t('editor.alignLeft')
                  : t('editor.alignRight');
            return (
              <button
                key={align}
                className="flex flex-1 items-center justify-center rounded-lg border border-border py-2 hover:bg-surface-muted aria-pressed:border-primary aria-pressed:bg-primary/10 aria-pressed:text-primary"
                type="button"
                title={label}
                aria-label={label}
                aria-pressed={design.align === align}
                onClick={() => change('align', design.align === align ? undefined : align)}
              >
                <Icon aria-hidden size={17} />
              </button>
            );
          })}
        </div>
        <label className={row}>
          {l.font}
          <select
            data-testid="visual-font"
            value={design.font ?? ''}
            className={inputSmClass + ' !w-36'}
            onChange={(e) => change('font', (e.target.value as BlockDesign['font']) || undefined)}
          >
            <option value="">{l.theme}</option>
            <option value="sans">System UI</option>
            <option value="serif">Georgia</option>
            <option value="mono">Monospace</option>
          </select>
        </label>
        <label className={row}>
          {l.weight}
          <select
            data-testid="visual-weight"
            value={design.weight ?? ''}
            className={inputSmClass + ' !w-36'}
            onChange={(e) =>
              change('weight', (Number(e.target.value) as BlockDesign['weight']) || undefined)
            }
          >
            <option value="">{l.theme}</option>
            {[400, 500, 600, 700, 800].map((weight) => (
              <option key={weight} value={weight}>
                {weight}
              </option>
            ))}
          </select>
        </label>
        {dimension('headingSize', t('content.colTitle'), 18, 96, 36)}
        {dimension('size', l.size, 12, 36, 16)}
      </section>
      <button
        type="button"
        data-testid="visual-reset"
        className="flex w-full items-center justify-center gap-1.5 rounded-lg border border-border p-2 text-sm hover:bg-surface-muted disabled:opacity-50"
        disabled={value === undefined}
        onClick={() => {
          setInvalidImage(false);
          update({}, 'reset');
        }}
      >
        <RotateCcw size={15} aria-hidden />
        {l.reset}
      </button>
    </div>
  );
}

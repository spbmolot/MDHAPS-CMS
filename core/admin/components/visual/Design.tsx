'use client';

import {
  AlignCenter,
  AlignLeft,
  AlignRight,
  RotateCcw,
  Copy,
  ClipboardPaste,
  EyeOff,
  Monitor,
  Tablet,
  Smartphone,
  Check,
} from 'lucide-react';
import { useState } from 'react';
import {
  isBlockDesign,
  isDesignImage,
  designLayer,
  resolveDesign,
  replaceLayer,
  type DesignSettings,
  type Viewport,
  type BlockDesign,
} from '../../../../packages/visual/design';
import MediaPicker from '@/components/MediaPicker';
import { inputSmClass } from '@/components/ui';
import { useI18n } from '@/lib/i18n';
import { layoutLabels } from './layoutLabels';
import { visualLabels } from './labels';

const row = 'flex min-w-0 items-center justify-between gap-2 text-sm';
const heading = 'mb-3 text-xs font-semibold uppercase tracking-wide text-muted';
const reset =
  'rounded-md p-1.5 text-muted hover:bg-surface-muted hover:text-primary disabled:invisible';

export default function Design({
  value,
  update,
  rtl,
  device,
  grid,
  artwork,
  layout,
  cell,
  clipboard,
  onCopy,
}: {
  device: Viewport;
  grid: boolean;
  artwork: boolean;
  layout: boolean;
  cell: boolean;
  clipboard?: BlockDesign;
  onCopy: (design: BlockDesign) => void;
  value: unknown;
  update: (value: BlockDesign, key: string) => void;
  rtl: boolean;
}) {
  const { locale, t } = useI18n();
  const l = visualLabels[locale];
  const all = isBlockDesign(value) ? value : {};
  const layer = designLayer(all, device);
  const design = resolveDesign(all, device);
  const g = layoutLabels[locale];
  const tracks = design.tracks ?? [1];
  const parent =
    device === 'desktop' ? {} : resolveDesign(all, device === 'tablet' ? 'desktop' : 'tablet');
  const Device = device === 'desktop' ? Monitor : device === 'tablet' ? Tablet : Smartphone;
  const [copied, setCopied] = useState(false);
  const hasLayer = Object.keys(layer).length > 0;
  function setLayer(next: DesignSettings, key: string) {
    setCopied(false);
    update(replaceLayer(all, device, next), device + '.' + key);
  }
  const [invalidImage, setInvalidImage] = useState(false);
  // A leading digit may be below the minimum while the user types a size.
  // Keep it in the input only, never in history or in the persisted design.
  const [partial, setPartial] = useState<{ key: string; text: string }>();
  function change<K extends keyof DesignSettings>(key: K, v: DesignSettings[K]) {
    const next = { ...layer };
    if (v === undefined) delete next[key];
    else next[key] = v;
    setLayer(next, key);
  }
  function clear(key: keyof DesignSettings, label: string) {
    const name = l.reset + ' · ' + label;
    return (
      <button
        type="button"
        className={reset}
        title={name}
        aria-label={name}
        data-testid={'visual-clear-' + key}
        disabled={layer[key] === undefined}
        onClick={() => change(key, undefined)}
      >
        <RotateCcw size={14} aria-hidden />
      </button>
    );
  }
  function dimension(
    key: 'padX' | 'padY' | 'size' | 'headingSize' | 'radius' | 'gap',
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
            placeholder={parent[key] === undefined ? '—' : String(parent[key])}
            min={min}
            max={max}
            value={partial?.key === key ? partial.text : (layer[key] ?? '')}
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
    const draft = partial?.key === key ? partial.text : undefined;
    return (
      <div className={row}>
        <label className="flex-1" htmlFor={'visual-' + key}>
          {label}
        </label>
        <div
          className="flex items-center gap-2 rounded-lg border border-border px-2 py-1.5 text-xs focus-within:border-primary"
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
          <input
            type="text"
            aria-label={label + ' · HEX'}
            data-testid={'visual-' + key + '-hex'}
            className="w-[76px] bg-transparent text-center font-mono uppercase outline-none aria-invalid:text-danger"
            autoComplete="off"
            spellCheck={false}
            placeholder={l.theme}
            value={draft ?? current?.toUpperCase() ?? ''}
            aria-invalid={!!draft && !/^#?[0-9a-f]{6}$/i.test(draft)}
            onBlur={() => setPartial(undefined)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') e.currentTarget.blur();
            }}
            onChange={(e) => {
              const input = e.target.value.trim();
              setPartial({ key, text: input });
              if (!input) change(key, undefined);
              else if (/^#?[0-9a-f]{6}$/i.test(input)) {
                change(key, '#' + input.replace(/^#/, '').toUpperCase());
              }
            }}
          />
        </div>
        {clear(key, label)}
      </div>
    );
  }
  return (
    <div className="space-y-5" data-testid="visual-inspector">
      <section className="space-y-2 rounded-xl border border-border bg-surface-muted p-3">
        <div className={row}>
          <h3 className="flex items-center gap-2 font-semibold">
            <Device className="text-primary" size={16} aria-hidden />
            {device === 'desktop' ? l.base : l[device]}
          </h3>
          <button
            type="button"
            className={reset}
            disabled={!hasLayer}
            data-testid="visual-reset-device"
            title={l.resetDevice}
            aria-label={l.resetDevice}
            onClick={() => {
              setInvalidImage(false);
              setLayer({}, 'reset');
            }}
          >
            <RotateCcw size={15} aria-hidden />
          </button>
        </div>
        <p className="text-xs leading-relaxed text-muted">{l[`${device}Hint`]}</p>
        <div className={row + ' border-t border-border pt-2'}>
          <label htmlFor="visual-hidden" className="flex flex-1 cursor-pointer items-center gap-2">
            <EyeOff size={15} aria-hidden /> {l.hide}
          </label>
          <input
            type="checkbox"
            id="visual-hidden"
            data-testid="visual-hidden"
            className="h-4 w-4 cursor-pointer accent-primary"
            checked={design.hidden ?? false}
            onChange={(e) =>
              change(
                'hidden',
                e.target.checked === (parent.hidden ?? false) ? undefined : e.target.checked
              )
            }
          />
          {clear('hidden', l.hide)}
        </div>
      </section>
      {cell && (
        <div className={row}>
          <label className="flex-1" htmlFor="visual-span">
            {g.span}
          </label>
          <select
            id="visual-span"
            data-testid="visual-span"
            className={inputSmClass + ' !w-20'}
            value={design.span ?? 1}
            onChange={(e) => change('span', Number(e.target.value))}
          >
            {[1, 2, 3, 4].map((n) => (
              <option value={n} key={n}>
                {n}
              </option>
            ))}
          </select>
          {clear('span', g.span)}
        </div>
      )}
      {layout && (
        <section className="space-y-4 border-t border-border pt-4">
          <div className={row}>
            <label className="flex-1" htmlFor="visual-tracks">
              {l.columns}
            </label>
            <select
              id="visual-tracks"
              className={inputSmClass + ' !w-20'}
              data-testid="visual-tracks"
              value={tracks.length}
              onChange={(e) => change('tracks', Array(Number(e.target.value)).fill(1))}
            >
              {[1, 2, 3, 4].map((n) => (
                <option value={n} key={n}>
                  {n}
                </option>
              ))}
            </select>
            {clear('tracks', l.columns)}
          </div>
          <div className="flex gap-1 rounded-lg border border-border p-1" aria-label={g.tracks}>
            {tracks.map((n, i) => (
              <span
                key={i}
                style={{ flex: n }}
                className="min-w-0 rounded-md bg-primary/10 py-2 text-center font-mono text-xs text-primary"
              >
                {n}
              </span>
            ))}
          </div>
          <div className="flex flex-wrap gap-1">
            {[
              [1, 1],
              [1, 2],
              [2, 1],
              [1, 2, 1],
              [2, 1, 1],
              [1, 1, 1, 1],
            ].map((parts) => (
              <button
                key={parts.join()}
                type="button"
                aria-pressed={parts.join() === tracks.join()}
                className="rounded-md border border-border px-2 py-1 text-xs aria-pressed:border-primary aria-pressed:text-primary"
                onClick={() => change('tracks', parts)}
              >
                {parts.join(':')}
              </button>
            ))}
          </div>
          {tracks.length > 1 && (
            <div className="space-y-2">
              <h3 className={heading}>{g.tracks}</h3>
              {tracks.map((n, i) => (
                <label className={row} key={i}>
                  <span>{i + 1}</span>
                  <input
                    type="range"
                    min="1"
                    max="12"
                    step="1"
                    className="min-w-0 flex-1 accent-primary"
                    data-testid={'visual-track-' + i}
                    aria-label={g.tracks + ' ' + (i + 1)}
                    value={n}
                    onChange={(e) =>
                      change(
                        'tracks',
                        tracks.map((v, j) => (i === j ? e.target.valueAsNumber : v))
                      )
                    }
                  />
                  <span className="w-8 text-end font-mono text-xs">{n}fr</span>
                </label>
              ))}
            </div>
          )}
          <div className={row}>
            <label className="flex-1" htmlFor="visual-vertical">
              {g.vertical}
            </label>
            <select
              id="visual-vertical"
              data-testid="visual-vertical"
              className={inputSmClass + ' !w-32'}
              value={design.vertical ?? 'stretch'}
              onChange={(e) => change('vertical', e.target.value as DesignSettings['vertical'])}
            >
              {(['start', 'center', 'end', 'stretch'] as const).map((k) => (
                <option key={k} value={k}>
                  {g[k]}
                </option>
              ))}
            </select>
            {clear('vertical', g.vertical)}
          </div>
          {dimension('gap', l.gap, 0, 96, 24)}
        </section>
      )}
      {grid && (
        <section className="space-y-4">
          <div className={row}>
            <span className="flex-1" id="visual-columns">
              {l.columns}
            </span>
            <div role="group" aria-labelledby="visual-columns" className="flex gap-1" dir="ltr">
              {([1, 2, 3, 4] as const).map((n) => (
                <button
                  type="button"
                  key={n}
                  data-testid={'visual-columns-' + n}
                  className="size-8 rounded-lg border border-border text-xs font-medium hover:bg-surface-muted aria-pressed:border-primary aria-pressed:bg-primary/10 aria-pressed:text-primary"
                  aria-pressed={design.columns === n}
                  onClick={() => change('columns', layer.columns === n ? undefined : n)}
                >
                  {n}
                </button>
              ))}
            </div>
            {clear('columns', l.columns)}
          </div>
          {dimension('gap', l.gap, 0, 96, 24)}
        </section>
      )}
      <section className="space-y-3 border-t border-border pt-4">
        <h3 className={heading}>{l.spaces}</h3>
        {dimension('padY', l.padY, 0, 160, 0)}
        {dimension('padX', l.padX, 0, 120, 0)}
        {dimension('radius', l.radius, 0, 80, 0)}
      </section>
      <section className="space-y-3 border-t border-border pt-4">
        {swatch('color', l.color, '#132630')}
        {swatch('background', l.background, '#eff4f5')}
        {artwork && (
          <div className={row}>
            <label className="flex-1" htmlFor="visual-artwork">
              {g.artwork}
            </label>
            <select
              data-testid="visual-artwork"
              id="visual-artwork"
              className={inputSmClass + ' !w-36'}
              value={design.artwork ?? 'theme'}
              onChange={(e) => change('artwork', e.target.value as DesignSettings['artwork'])}
            >
              <option value="theme">{l.theme}</option>
              <option value="pottery">Sora</option>
              <option value="product">Loopline</option>
              <option value="cabin">Bruma</option>
            </select>
            {clear('artwork', g.artwork)}
          </div>
        )}
        <div className={row}>
          <label htmlFor="visual-image">{l.image}</label>
          {clear('backgroundImage', l.image)}
        </div>
        <MediaPicker
          id="visual-image"
          kind="image"
          inputClass={inputSmClass}
          libraryOnly
          value={design.backgroundImage ?? ''}
          placeholder={design.backgroundImage === null ? l.noImage : undefined}
          onChange={(url) => {
            setInvalidImage(!!url && !isDesignImage(url));
            if (!url || isDesignImage(url))
              change('backgroundImage', url || (parent.backgroundImage ? null : undefined));
          }}
        />
        {invalidImage && (
          <p role="alert" className="text-sm text-danger">
            {l.uploads}
          </p>
        )}
      </section>
      {!layout && (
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
                  onClick={() => change('align', layer.align === align ? undefined : align)}
                >
                  <Icon aria-hidden size={17} />
                </button>
              );
            })}
            {clear('align', l.type)}
          </div>
          <label className={row}>
            {l.font}
            <select
              data-testid="visual-font"
              value={layer.font ?? ''}
              className={inputSmClass + ' !w-36'}
              onChange={(e) => change('font', (e.target.value as BlockDesign['font']) || undefined)}
            >
              <option value="">
                {parent.font
                  ? ({ sans: 'System UI', serif: 'Georgia', mono: 'Monospace' } as const)[
                      parent.font
                    ]
                  : l.theme}
              </option>
              <option value="sans">System UI</option>
              <option value="serif">Georgia</option>
              <option value="mono">Monospace</option>
            </select>
          </label>
          <label className={row}>
            {l.weight}
            <select
              data-testid="visual-weight"
              value={layer.weight ?? ''}
              className={inputSmClass + ' !w-36'}
              onChange={(e) =>
                change('weight', (Number(e.target.value) as BlockDesign['weight']) || undefined)
              }
            >
              <option value="">{parent.weight ?? l.theme}</option>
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
      )}
      <div className="grid grid-cols-2 gap-2 border-t border-border pt-4">
        <button
          type="button"
          data-testid="visual-copy-style"
          className="flex items-center justify-center gap-1.5 rounded-lg border border-border p-2 text-xs hover:bg-surface-muted disabled:opacity-50"
          onClick={() => {
            onCopy(all);
            setCopied(true);
          }}
          disabled={!Object.keys(all).length}
        >
          {copied && all === clipboard ? (
            <Check size={15} aria-hidden />
          ) : (
            <Copy size={15} aria-hidden />
          )}
          {copied && all === clipboard ? l.copied : l.copyStyle}
        </button>
        <button
          type="button"
          data-testid="visual-paste-style"
          className="flex items-center justify-center gap-1.5 rounded-lg border border-border p-2 text-xs hover:bg-surface-muted disabled:opacity-50"
          onClick={() => {
            if (clipboard) update(structuredClone(clipboard), 'paste');
          }}
          disabled={!clipboard || all === clipboard}
        >
          <ClipboardPaste size={15} aria-hidden /> {l.pasteStyle}
        </button>
      </div>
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
        {l.resetAll}
      </button>
    </div>
  );
}

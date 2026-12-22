'use client';

import { useId, type PointerEvent } from 'react';
import { Crosshair, RotateCcw } from 'lucide-react';
import type { FocalPoint } from '@mdhaps/sdk';
import { useT } from '@/lib/i18n';
import { objectPosition } from '@/lib/media';

interface Props {
  src: string;
  alt: string;
  value: FocalPoint | null;
  disabled: boolean;
  onChange: (point: FocalPoint | null) => void;
}

const clamp = (value: number) => Math.max(0, Math.min(1, Math.round(value * 1000) / 1000));

export default function FocalPointPicker({ src, alt, value, disabled, onChange }: Props) {
  const t = useT();
  const hint = useId();
  const { x, y } = value ?? { x: 0.5, y: 0.5 };
  const label = `${Math.round(x * 100)}% × ${Math.round(y * 100)}%`;

  function choose(event: PointerEvent<HTMLButtonElement>) {
    const rect = event.currentTarget.getBoundingClientRect();
    if (disabled || !rect.width || !rect.height) return;
    onChange({
      x: clamp((event.clientX - rect.left) / rect.width),
      y: clamp((event.clientY - rect.top) / rect.height),
    });
  }

  return (
    <div className="space-y-2 mb-4">
      <div className="flex items-center justify-between gap-2 text-sm">
        <span className="font-medium">{t('media.focus')}</span>
        <button
          type="button"
          className="inline-flex items-center gap-1 text-xs text-primary disabled:text-muted disabled:opacity-60"
          onClick={() => onChange(null)}
          disabled={disabled || !value}
        >
          <RotateCcw className="h-3 w-3" aria-hidden />
          {t('media.resetFocus')}
        </button>
      </div>
      <div className="flex items-center justify-center rounded-lg bg-surface-muted p-2">
        {/* The target wraps the actual pixels, not the letterboxed preview. */}
        <button
          type="button"
          data-testid="focal-point"
          aria-label={t('media.focus')}
          aria-describedby={hint}
          disabled={disabled}
          onClick={(event) => {
            if (event.detail === 0) onChange({ x: 0.5, y: 0.5 });
          }}
          className="relative block max-w-full touch-none cursor-crosshair focus-visible:ring-2 focus-visible:ring-ring"
          onPointerDown={(event) => {
            if (event.button !== 0 || !event.isPrimary) return;
            event.currentTarget.setPointerCapture(event.pointerId);
            choose(event);
          }}
          onPointerMove={(event) => {
            if (event.currentTarget.hasPointerCapture(event.pointerId)) choose(event);
          }}
          onKeyDown={(event) => {
            const step = event.shiftKey ? 0.1 : 0.01;
            const dx = event.key === 'ArrowRight' ? step : event.key === 'ArrowLeft' ? -step : 0;
            const dy = event.key === 'ArrowDown' ? step : event.key === 'ArrowUp' ? -step : 0;
            if (dx || dy) {
              event.preventDefault();
              onChange({ x: clamp(x + dx), y: clamp(y + dy) });
            } else if (event.key === 'Home') {
              event.preventDefault();
              onChange(null);
            }
          }}
        >
          <img
            src={src}
            alt={alt}
            draggable={false}
            className="block max-h-56 max-w-full rounded"
          />
          <span
            className="pointer-events-none absolute -translate-x-1/2 -translate-y-1/2 rounded-full bg-black/50 text-white shadow-lg ring-2 ring-white"
            style={{ left: `${x * 100}%`, top: `${y * 100}%` }}
            aria-hidden
          >
            <Crosshair className="h-5 w-5" />
          </span>
        </button>
      </div>
      <div className="flex items-center gap-3">
        <img
          src={src}
          alt=""
          className="h-14 w-14 shrink-0 rounded object-cover"
          style={{ objectPosition: objectPosition(value) }}
        />
        <div className="text-xs text-muted">
          <output className="block font-medium text-foreground tabular-nums">{label}</output>
          <span id={hint}>{t('media.focusHint')}</span>
        </div>
      </div>
    </div>
  );
}

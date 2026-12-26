import { useId, useRef, useState } from 'react';
import { isWatermark, usePluginActions } from '@/components/PluginActionButtons';
import { btnSmSecondary, inputSmClass } from '@/components/ui';
import { useI18n } from '@/lib/i18n';
import { callPluginAction } from '@/lib/pluginActions';
import type { PhotoCopyProps } from './PhotoStudio';
import { watermarkLabels } from './watermarkLabels';

type Message = 'invalid' | 'shorter' | 'size' | 'limit' | 'failed' | 'upload';

class StampError extends Error {
  constructor(public readonly reason: Message) {
    super(reason);
  }
}

function outputSize(width: number, height: number) {
  if (
    !Number.isSafeInteger(width) ||
    !Number.isSafeInteger(height) ||
    Math.min(width, height) < 64 ||
    width * height > 24_000_000
  )
    return null;
  const scale = Math.min(1, 16383 / Math.max(width, height));
  const size = { width: Math.round(width * scale), height: Math.round(height * scale) };
  // Keep space for a 12px font and four 6px margins even on long panoramas.
  return Math.min(size.width, size.height) >= 36 ? size : null;
}

async function stamp(
  url: string,
  filename: string,
  text: string,
  direction: 'ltr' | 'rtl',
  plan: Record<string, unknown>
) {
  const { signature, fontSize, padding } = plan;
  if (
    signature !== text ||
    typeof fontSize !== 'number' ||
    typeof padding !== 'number' ||
    !Number.isSafeInteger(fontSize) ||
    fontSize < 12 ||
    !Number.isSafeInteger(padding) ||
    padding < 1
  )
    throw new Error();

  const image = new Image();
  image.crossOrigin = 'anonymous';
  image.src = url;
  await image.decode();
  const size = outputSize(image.naturalWidth, image.naturalHeight);
  if (!size || 4 * padding + fontSize > Math.min(size.width, size.height))
    throw new StampError('size');
  const canvas = document.createElement('canvas');
  canvas.width = size.width;
  canvas.height = size.height;
  const ctx = canvas.getContext('2d');
  if (!ctx) throw new Error();
  ctx.imageSmoothingQuality = 'high';
  ctx.drawImage(image, 0, 0, canvas.width, canvas.height);
  ctx.direction = direction;
  ctx.font = 'bold ' + fontSize + 'px sans-serif';
  const available = canvas.width - 4 * padding;
  const {
    width: measured,
    actualBoundingBoxAscent,
    actualBoundingBoxDescent,
  } = ctx.measureText(text);
  if (actualBoundingBoxAscent + actualBoundingBoxDescent <= 0) throw new StampError('invalid');
  if (measured > available * 1.5 || measured <= 0) throw new StampError('shorter');
  const boxWidth = Math.min(measured, available) + 2 * padding;
  const boxHeight = fontSize + 2 * padding;
  const left = canvas.width - padding - boxWidth;
  const top = canvas.height - padding - boxHeight;
  ctx.fillStyle = 'rgba(0,0,0,0.72)';
  ctx.fillRect(left, top, boxWidth, boxHeight);
  ctx.fillStyle = '#fff';
  ctx.textBaseline = 'middle';
  ctx.textAlign = 'center';
  ctx.fillText(text, left + boxWidth / 2, top + boxHeight / 2, available);
  const blob = await new Promise<Blob | null>((resolve) =>
    canvas.toBlob(resolve, 'image/webp', 0.92)
  );
  if (blob?.type !== 'image/webp' || !blob.size) throw new Error();
  if (blob.size > 10 * 1024 * 1024) throw new StampError('limit');
  return new File(
    [blob],
    Array.from(filename.replace(/\.[^.]+$/, ''))
      .slice(0, 200)
      .join('') + '-watermarked.webp',
    {
      type: blob.type,
    }
  );
}

export default function Watermark({
  photo,
  url,
  disabled,
  setWorking,
  upload,
  refresh,
}: PhotoCopyProps) {
  const action = usePluginActions('media-library').find(isWatermark);
  const { locale, t } = useI18n();
  const labels = watermarkLabels[locale];
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const [text, setText] = useState('');
  const [result, setResult] = useState<string | null>(null);
  const [error, setError] = useState<Message | null>(null);
  if (!action || !['image/jpeg', 'image/png', 'image/webp'].includes(photo.mime_type)) return null;
  if (!photo.width || !photo.height || !outputSize(photo.width, photo.height))
    return (
      <p className="text-sm text-muted">
        {labels.title} · {labels.size}
      </p>
    );

  const signature = text.trim();
  const valid =
    signature.length <= 64 &&
    /[\p{L}\p{N}\p{S}]/u.test(signature) &&
    !/[\p{Cc}\p{Bidi_Control}]/u.test(signature);
  const messages = { ...labels, failed: t('pluginActions.failed'), upload: t('media.uploadError') };
  const message = error ? messages[error] : text && !valid ? labels.invalid : '';

  async function run() {
    if (!action || disabled || !valid || !input.current) return;
    const direction = getComputedStyle(input.current).direction === 'rtl' ? 'rtl' : 'ltr';
    setWorking(true);
    setError(null);
    setResult(null);
    try {
      const plan = await callPluginAction(action, {
        width: photo.width,
        height: photo.height,
        text: signature,
      });
      if (!plan.ok) throw new Error();
      const copy = await stamp(url, photo.filename, signature, direction, plan.data);
      try {
        await upload(copy);
      } catch {
        throw new StampError('upload');
      }
      setResult(copy.name);
      refresh();
    } catch (err) {
      setError(err instanceof StampError ? err.reason : 'failed');
    } finally {
      setWorking(false);
    }
  }

  return (
    <div className="flex w-full min-w-0 flex-wrap items-center gap-2">
      <label htmlFor={id} className="text-sm font-semibold">
        {labels.title}
      </label>
      <input
        ref={input}
        id={id}
        className={inputSmClass}
        dir="auto"
        aria-invalid={(!!text && !valid) || error === 'shorter' || error === 'invalid'}
        aria-describedby={message ? id + '-message' : undefined}
        placeholder="© MDHAPS"
        maxLength={64}
        value={text}
        disabled={disabled}
        onChange={(event) => {
          setText(event.target.value);
          setError(null);
          setResult(null);
        }}
      />
      <button type="button" className={btnSmSecondary} disabled={disabled || !valid} onClick={run}>
        {labels.title} · WebP
      </button>
      {result && (
        <span role="status" className="break-all text-sm">
          {result}
        </span>
      )}
      {message && (
        <span id={id + '-message'} role="alert" className="text-sm text-danger">
          {message}
        </span>
      )}
    </div>
  );
}

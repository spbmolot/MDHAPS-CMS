import { useState } from 'react';
import { isWatermark, usePluginActions } from '@/components/PluginActionButtons';
import { btnSmSecondary, inputSmClass } from '@/components/ui';
import { useT } from '@/lib/i18n';
import { callPluginAction } from '@/lib/pluginActions';
import type { PhotoCopyProps } from './PhotoStudio';

async function stamp(url: string, filename: string, plan: Record<string, unknown>) {
  const { signature, fontSize, padding } = plan;
  if (
    typeof signature !== 'string' ||
    !signature.trim() ||
    signature.length > 64 ||
    typeof fontSize !== 'number' ||
    typeof padding !== 'number' ||
    ![fontSize, padding].every((n) => Number.isSafeInteger(n) && n > 0)
  )
    throw new Error();

  const image = new Image();
  image.crossOrigin = 'anonymous';
  image.src = url;
  await image.decode();
  const { naturalWidth: width, naturalHeight: height } = image;
  if (width * height > 24000000) throw new Error();
  const canvas = document.createElement('canvas');
  const webpMaxSide = 16383;
  const scale = Math.min(1, webpMaxSide / Math.max(width, height));
  canvas.width = Math.max(1, Math.round(width * scale));
  canvas.height = Math.max(1, Math.round(height * scale));
  const ctx = canvas.getContext('2d');
  if (!ctx) throw new Error();
  ctx.scale(canvas.width / width, canvas.height / height);
  ctx.drawImage(image, 0, 0);
  ctx.font = 'bold ' + fontSize + 'px sans-serif';
  const available = width - 4 * padding;
  const measured = ctx.measureText(signature).width;
  if (measured > available * 1.5 || measured <= 0 || fontSize + 4 * padding > height)
    throw new Error();
  const boxWidth = Math.min(measured, available) + 2 * padding;
  const boxHeight = fontSize + 2 * padding;
  const left = width - padding - boxWidth;
  const top = height - padding - boxHeight;
  ctx.fillStyle = 'rgba(0,0,0,0.72)';
  ctx.fillRect(left, top, boxWidth, boxHeight);
  ctx.fillStyle = '#fff';
  ctx.textBaseline = 'middle';
  ctx.textAlign = 'center';
  ctx.fillText(signature, left + boxWidth / 2, top + boxHeight / 2, available);
  const blob = await new Promise<Blob | null>((resolve) =>
    canvas.toBlob(resolve, 'image/webp', 0.92)
  );
  if (blob?.type !== 'image/webp' || blob.size > 10 * 1024 * 1024) throw new Error();
  return new File([blob], filename.replace(/\.[^.]+$/, '').slice(0, 200) + '-watermarked.webp', {
    type: blob.type,
  });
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
  const t = useT();
  const [text, setText] = useState('');
  const [result, setResult] = useState<string | null>(null);
  if (
    !action ||
    !photo.width ||
    !photo.height ||
    !['image/jpeg', 'image/png', 'image/webp'].includes(photo.mime_type)
  )
    return null;

  async function run() {
    if (!action || disabled || !text.trim()) return;
    setWorking(true);
    setResult(null);
    try {
      const plan = await callPluginAction(action, {
        width: photo.width,
        height: photo.height,
        text,
      });
      if (!plan.ok) throw new Error();
      const copy = await stamp(url, photo.filename, plan.data);
      await upload(copy);
      setResult(copy.name);
      refresh();
    } catch {
      setResult('');
    } finally {
      setWorking(false);
    }
  }

  return (
    <div className="flex w-full min-w-0 flex-wrap items-center gap-2">
      <input
        className={inputSmClass}
        aria-label={action.label}
        placeholder="© MDHAPS"
        maxLength={64}
        value={text}
        disabled={disabled}
        onChange={(event) => {
          setText(event.target.value);
          setResult(null);
        }}
      />
      <button
        type="button"
        className={btnSmSecondary}
        disabled={disabled || !text.trim()}
        onClick={run}
      >
        {action.label} · WebP
      </button>
      {result && (
        <span role="status" className="break-all text-sm">
          {result}
        </span>
      )}
      {result === '' && (
        <span role="alert" className="text-sm text-danger">
          {t('pluginActions.failed')}
        </span>
      )}
    </div>
  );
}

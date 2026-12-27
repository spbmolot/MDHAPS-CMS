import { useState } from 'react';
import { Copy } from 'lucide-react';
import { isImagePalette, usePluginActions } from '@/components/PluginActionButtons';
import { btnSmSecondary } from '@/components/ui';
import { useI18n } from '@/lib/i18n';
import { actionLabel, callPluginAction } from '@/lib/pluginActions';

export const copyLabel = {
  en: 'Copy',
  ru: 'Скопировать',
  de: 'Kopieren',
  es: 'Copiar',
  fr: 'Copier',
  pt: 'Copiar',
  ar: 'نسخ',
  zh: '复制',
  ja: 'コピー',
  hi: 'कॉपी करें',
};

async function histogram(url: string) {
  const image = new Image();
  image.crossOrigin = 'anonymous';
  image.src = url;
  await image.decode();
  const { naturalWidth: width, naturalHeight: height } = image;
  if (!width || !height || width * height > 24000000) throw new Error();

  const canvas = document.createElement('canvas');
  const ctx = canvas.getContext('2d', { willReadFrequently: true });
  if (!ctx) throw new Error();
  const counts = new Map<number, number>();
  let overflow = false;
  function count(pixels: Uint8ClampedArray) {
    for (let i = 0; i < pixels.length; i += 4) {
      if (!pixels[i + 3]) continue;
      const rgb = (pixels[i] << 16) | (pixels[i + 1] << 8) | pixels[i + 2];
      const previous = counts.get(rgb);
      if (previous === undefined && counts.size === 4096) {
        overflow = true;
        continue;
      }
      counts.set(rgb, (previous ?? 0) + 1);
    }
  }

  // Scan flat artwork exactly, including one-pixel accents. Bound memory and
  // the histogram sent to the plugin for photographs with many colors.
  canvas.width = width;
  canvas.height = Math.min(height, 128);
  for (let y = 0; y < height; y += canvas.height) {
    const rows = Math.min(canvas.height, height - y);
    ctx.clearRect(0, 0, width, rows);
    ctx.drawImage(image, 0, y, width, rows, 0, 0, width, rows);
    count(ctx.getImageData(0, 0, width, rows).data);
  }
  if (overflow) {
    const visible = Array.from(counts);
    counts.clear();
    canvas.width = canvas.height = 64;
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(image, 0, 0, 64, 64);
    count(ctx.getImageData(0, 0, 64, 64).data);
    if (!counts.size) return visible;
  }
  return Array.from(counts);
}

export default function ImagePalette({ url, disabled }: { url: string; disabled: boolean }) {
  const action = usePluginActions('media-library').find(isImagePalette);
  const { t, locale } = useI18n();
  const [colors, setColors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const [copied, setCopied] = useState('');
  if (!action) return null;

  async function run() {
    if (!action) return;
    setBusy(true);
    setFailed(false);
    setCopied('');
    setColors([]);
    try {
      const result = await callPluginAction(action, { counts: await histogram(url) });
      const values = result.ok && result.data.colors;
      if (
        !Array.isArray(values) ||
        !values.length ||
        values.length > 2 ||
        !values.every((value) => typeof value === 'string' && /^#[0-9A-F]{6}$/.test(value)) ||
        new Set(values).size !== values.length
      )
        throw new Error();
      setColors(values);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }

  async function copy(value: string) {
    setBusy(true);
    setFailed(false);
    setCopied('');
    try {
      await navigator.clipboard.writeText(value);
      setCopied(value);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mt-2 flex flex-wrap items-center gap-2">
      <button type="button" className={btnSmSecondary} disabled={disabled || busy} onClick={run}>
        {actionLabel(action, locale)}
      </button>
      {colors.map((color) => (
        <button
          key={color}
          type="button"
          className={btnSmSecondary}
          disabled={busy}
          aria-label={copyLabel[locale] + ' ' + color}
          onClick={() => copy(color)}
        >
          <span className="h-4 w-4 rounded border" style={{ backgroundColor: color }} />
          <bdi>{color}</bdi> <Copy className="h-4 w-4" />
        </button>
      ))}
      {colors.length === 2 && (
        <button
          type="button"
          className={btnSmSecondary}
          disabled={busy}
          onClick={() => copy(colors.join(' '))}
        >
          {copyLabel[locale]} 2 HEX
        </button>
      )}
      {copied && (
        <span role="status" className="text-sm">
          {t('apiKeys.copied')}: <bdi>{copied}</bdi>
        </span>
      )}
      {failed && (
        <span role="alert" className="text-sm text-danger">
          {t('pluginActions.failed')}
        </span>
      )}
    </div>
  );
}

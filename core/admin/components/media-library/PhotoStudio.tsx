import { useState } from 'react';
import type { FocalPoint } from '@mdhaps/sdk';
import { usePluginActions, isPhotoStudio } from '@/components/PluginActionButtons';
import { btnSmSecondary } from '@/components/ui';
import { actionLabel, callPluginAction } from '@/lib/pluginActions';
import { libraryLabels } from './labels';
import { useI18n } from '@/lib/i18n';

const outputs = ['cover.jpg', 'thumbnail.jpg', 'copy.webp'];
const maxUploadBytes = 10 * 1024 * 1024; // media_library.MAX_FILE_SIZE

async function renderCopies(url: string, filename: string, frames: unknown) {
  if (!Array.isArray(frames) || frames.length !== outputs.length) throw new Error();
  const image = new Image();
  image.crossOrigin = 'anonymous';
  image.src = url;
  await image.decode();
  const canvas = document.createElement('canvas');
  const ctx = canvas.getContext('2d');
  if (!ctx) throw new Error();
  const files: File[] = [];
  for (const [index, suffix] of outputs.entries()) {
    const { left, top, w, h, width, height } = frames[index];
    if (
      ![width, height].every((n) => Number.isInteger(n) && n > 0 && n <= 4096) ||
      ![left, top, w, h].every(Number.isFinite) ||
      w <= 0 ||
      h <= 0
    )
      throw new Error();
    const type = suffix.endsWith('.jpg') ? 'image/jpeg' : 'image/webp';
    let blob: Blob | null = null;
    for (const scale of [1, 0.75, 0.5, 0.25]) {
      canvas.width = Math.max(1, Math.round(width * scale));
      canvas.height = Math.max(1, Math.round(height * scale));
      if (type === 'image/jpeg') {
        ctx.fillStyle = '#fff';
        ctx.fillRect(0, 0, canvas.width, canvas.height);
      }
      ctx.imageSmoothingQuality = 'high';
      ctx.drawImage(image, left, top, w, h, 0, 0, canvas.width, canvas.height);
      blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, type, 0.86));
      if (blob?.type !== type) throw new Error();
      if (blob.size <= maxUploadBytes) break;
    }
    if (!blob || blob.size > maxUploadBytes) throw new Error();
    files.push(
      new File([blob], filename.replace(/\.[^.]+$/, '').slice(0, 200) + '-' + suffix, { type })
    );
  }
  return files;
}

export interface PhotoCopyProps {
  photo: { filename: string; width: number | null; height: number | null; mime_type: string };
  url: string;
  disabled: boolean;
  setWorking: (value: boolean) => void;
  upload: (file: File) => Promise<void>;
  refresh: () => void;
}

export default function PhotoStudio({
  photo,
  url,
  focus,
  disabled,
  setWorking,
  upload,
  refresh,
}: PhotoCopyProps & { focus: FocalPoint | null }) {
  const action = usePluginActions('media-library').find(isPhotoStudio);
  const { t, locale } = useI18n();
  const [pending, setPending] = useState<File[]>([]);
  const [failed, setFailed] = useState(false);
  const [saved, setSaved] = useState(0);
  if (
    !action ||
    !photo.width ||
    !photo.height ||
    !['image/jpeg', 'image/png', 'image/webp'].includes(photo.mime_type)
  )
    return null;

  async function run() {
    if (!action || disabled) return;
    setWorking(true);
    setFailed(false);
    let remaining = pending;
    try {
      if (!remaining.length) {
        setSaved(0);
        const result = await callPluginAction(action, {
          width: photo.width,
          height: photo.height,
          focus,
        });
        if (!result.ok) throw new Error();
        remaining = await renderCopies(url, photo.filename, result.data.frames);
      }
      while (remaining.length) {
        await upload(remaining[0]);
        remaining = remaining.slice(1);
        setSaved(outputs.length - remaining.length);
      }
    } catch {
      setFailed(true);
    } finally {
      setPending(remaining);
      setWorking(false);
      refresh();
    }
  }

  return (
    <>
      <button type="button" disabled={disabled} onClick={run} className={btnSmSecondary}>
        {actionLabel(action, locale)} · 16:9 + 1:1 + WebP
      </button>
      {saved > 0 && (
        <span role="status" className="text-sm">
          {libraryLabels[locale].copies} · {saved}/{outputs.length}
        </span>
      )}
      {failed && (
        <span role="alert" className="text-sm text-danger">
          {t('pluginActions.failed')}
        </span>
      )}
    </>
  );
}

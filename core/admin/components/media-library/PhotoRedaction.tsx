import { useRef, useState, type PointerEvent } from 'react';
import { isPhotoRedaction, usePluginActions } from '@/components/PluginActionButtons';
import { btnSmSecondary, btnSmSuccess, inputSmClass } from '@/components/ui';
import { useI18n } from '@/lib/i18n';
import { callPluginAction } from '@/lib/pluginActions';

import { libraryLabels } from './labels';

const maxPixels = 24_000_000;
const maxPngBytes = 10 * 1024 * 1024;
const maskColor = '#000000';

type Point = { x: number; y: number };
type Area = { left: number; top: number; right: number; bottom: number };

function point(event: PointerEvent<HTMLCanvasElement>) {
  const canvas = event.currentTarget;
  const rect = canvas.getBoundingClientRect();
  return {
    x: Math.max(
      0,
      Math.min(canvas.width, ((event.clientX - rect.left) / rect.width) * canvas.width)
    ),
    y: Math.max(
      0,
      Math.min(canvas.height, ((event.clientY - rect.top) / rect.height) * canvas.height)
    ),
  };
}

function bounds(a: Point, b: Point): Area {
  return {
    left: Math.floor(Math.min(a.x, b.x)),
    top: Math.floor(Math.min(a.y, b.y)),
    right: Math.ceil(Math.max(a.x, b.x)),
    bottom: Math.ceil(Math.max(a.y, b.y)),
  };
}

interface Props {
  photo: { filename: string; mime_type: string; width: number | null; height: number | null };
  url: string;
  disabled: boolean;
  setWorking: (value: boolean) => void;
  upload: (file: File) => Promise<void>;
  refresh: () => void;
}

export default function PhotoRedaction({
  photo,
  url,
  disabled,
  setWorking,
  upload,
  refresh,
}: Props) {
  const action = usePluginActions('media-library').find(isPhotoRedaction);
  const { t, locale } = useI18n();
  const dialog = useRef<HTMLDialogElement>(null);
  const coordinates = useRef<HTMLFormElement>(null);
  const original = useRef<HTMLImageElement | null>(null);
  const preview = useRef<HTMLCanvasElement>(null);
  const [areas, setAreas] = useState<Area[]>([]);
  const [drag, setDrag] = useState<{ id: number; start: Point; end: Point } | null>(null);
  const [errorKey, setErrorKey] = useState<'open' | 'load' | 'plugin' | 'size' | 'upload' | null>(
    null
  );
  const [saved, setSaved] = useState(false);
  const labels = libraryLabels[locale];
  const { width, height } = photo;
  // The API leaves dimensions empty for undecodable images and files over its pixel limit.
  if (
    !action ||
    !width ||
    !height ||
    width * height > maxPixels ||
    !['image/jpeg', 'image/png', 'image/webp'].includes(photo.mime_type)
  )
    return null;

  function reset() {
    coordinates.current?.reset();
    const panel = coordinates.current?.closest('details');
    if (panel) panel.open = false;
    setAreas([]);
    setDrag(null);
    setErrorKey(null);
    original.current = null;
    if (preview.current) preview.current.width = 0;
  }

  async function open() {
    if (disabled || dialog.current?.open) return;
    setWorking(true);
    reset();
    setSaved(false);
    try {
      const image = new Image();
      image.crossOrigin = 'anonymous';
      image.src = url;
      await image.decode();
      const canvas = preview.current;
      const ctx = canvas?.getContext('2d');
      if (
        !canvas ||
        !ctx ||
        ctx.isContextLost?.() ||
        image.naturalWidth !== width ||
        image.naturalHeight !== height
      )
        throw new Error();
      canvas.width = image.naturalWidth;
      canvas.height = image.naturalHeight;
      ctx.drawImage(image, 0, 0);
      original.current = image;
      dialog.current?.showModal();
    } catch {
      setErrorKey('open');
    } finally {
      setWorking(false);
    }
  }

  // Only the live drag is an overlay. Committed masks and the exported PNG use
  // the same full-resolution pixels, even on a scaled or high-DPI display.
  function paint(canvas: HTMLCanvasElement, next: Area[]) {
    const ctx = canvas.getContext('2d');
    if (!ctx || !original.current || ctx.isContextLost?.()) return false;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(original.current, 0, 0);
    ctx.fillStyle = maskColor;
    for (const { left, top, right, bottom } of next) {
      ctx.fillRect(left, top, right - left, bottom - top);
    }
    return true;
  }

  function updateAreas(next: Area[]) {
    if (!preview.current || !paint(preview.current, next)) {
      setErrorKey('load');
      return false;
    }
    setErrorKey(null);
    setAreas(next);
    return true;
  }

  async function save() {
    const form = coordinates.current;
    if (
      form &&
      Array.from(form.querySelectorAll('input')).some(
        (input) => input.value || input.validity.badInput
      )
    ) {
      const panel = form.closest('details');
      if (panel) panel.open = true;
      if (form.reportValidity()) form.querySelector('button')?.focus();
      return;
    }
    const source = preview.current;
    if (!source || !action || disabled || drag || !areas.length) return;
    setWorking(true);
    setErrorKey(null);
    try {
      const { width, height } = source;
      const result = await callPluginAction(action, { width, height, areas });
      if (!result.ok || result.data.approved !== areas.length || result.data.fill !== maskColor) {
        setErrorKey('plugin');
        return;
      }
      if (preview.current !== source || !paint(source, areas)) {
        setErrorKey('load');
        return;
      }
      const blob = await new Promise<Blob | null>((resolve) => source.toBlob(resolve, 'image/png'));
      if (!blob?.size || blob.type !== 'image/png') throw new Error();
      if (blob.size > maxPngBytes) {
        setErrorKey('size');
        return;
      }
      const name = photo.filename.replace(/\.[^.]+$/, '').slice(0, 200) + '-redacted.png';
      await upload(new File([blob], name, { type: 'image/png' }));
      setSaved(true);
      dialog.current?.close();
      refresh();
    } catch {
      setErrorKey('upload');
    } finally {
      setWorking(false);
    }
  }

  const draft = drag && bounds(drag.start, drag.end);
  const errors = {
    open: t('media.loadError'),
    load: t('media.loadError'),
    plugin: t('pluginActions.failed'),
    size: labels.pngTooLarge,
    upload: t('media.uploadFailed'),
  };
  const error = errorKey && (
    <span role="alert" className="text-sm text-danger">
      {errors[errorKey]}
    </span>
  );
  return (
    <>
      <button type="button" disabled={disabled} onClick={open} className={btnSmSecondary}>
        {labels.redact}
      </button>
      {saved && (
        <span role="status" className="text-sm">
          {labels.copySaved}
        </span>
      )}
      {errorKey === 'open' && error}
      <dialog
        ref={dialog}
        aria-label={labels.redact}
        aria-busy={disabled}
        className="m-auto rounded-xl bg-background p-4 text-foreground backdrop:bg-black/60"
        onCancel={(event) => {
          if (disabled) event.preventDefault();
        }}
        onClose={(event) => {
          if (!event.currentTarget.open) reset();
        }}
      >
        <p className="mb-3 text-sm">{labels.redactHint}</p>
        <div className="relative mx-auto w-fit" dir="ltr">
          <canvas
            ref={preview}
            role="img"
            aria-label={photo.filename}
            className="block max-h-[65vh] max-w-[85vw] cursor-crosshair touch-none"
            onPointerDown={(event) => {
              if (disabled || drag || event.button !== 0) return;
              event.currentTarget.setPointerCapture(event.pointerId);
              const start = point(event);
              setDrag({ id: event.pointerId, start, end: start });
            }}
            onPointerMove={(event) => {
              if (drag?.id === event.pointerId) setDrag({ ...drag, end: point(event) });
            }}
            onPointerUp={(event) => {
              if (drag?.id !== event.pointerId) return;
              const end = point(event);
              if (end.x !== drag.start.x && end.y !== drag.start.y)
                updateAreas([...areas, bounds(drag.start, end)]);
              setDrag(null);
            }}
            onPointerCancel={(event) => {
              if (drag?.id === event.pointerId) setDrag(null);
            }}
            onLostPointerCapture={(event) => {
              if (drag?.id === event.pointerId) setDrag(null);
            }}
          />
          {draft && (
            <span
              aria-hidden="true"
              className="pointer-events-none absolute bg-black"
              style={{
                left: (draft.left / width) * 100 + '%',
                top: (draft.top / height) * 100 + '%',
                width: ((draft.right - draft.left) / width) * 100 + '%',
                height: ((draft.bottom - draft.top) / height) * 100 + '%',
              }}
            />
          )}
        </div>
        <p role="status" className="mt-2 text-sm">
          {labels.coveredAreas} · {areas.length}
        </p>
        <details className="mt-3 text-sm" dir="ltr">
          <summary className="cursor-pointer">X₁, Y₁ → X₂, Y₂ (%)</summary>
          <form
            ref={coordinates}
            className="mt-2 flex flex-wrap items-end gap-2"
            onInput={(event) => {
              const fields = event.currentTarget.elements;
              for (const axis of ['X', 'Y']) {
                const a = fields.namedItem(axis + '1') as HTMLInputElement;
                const b = fields.namedItem(axis + '2') as HTMLInputElement;
                b.setCustomValidity(
                  a.valueAsNumber === b.valueAsNumber ? axis + '1 ≠ ' + axis + '2' : ''
                );
              }
            }}
            onReset={(event) => {
              event.currentTarget
                .querySelectorAll('input')
                .forEach((input) => input.setCustomValidity(''));
            }}
            onSubmit={(event) => {
              event.preventDefault();
              const canvas = preview.current;
              if (!canvas || disabled || drag) return;
              const form = new FormData(event.currentTarget);
              const corner = (index: number) => ({
                x: (Number(form.get('X' + index)) * canvas.width) / 100,
                y: (Number(form.get('Y' + index)) * canvas.height) / 100,
              });
              const start = corner(1);
              const end = corner(2);
              if (start.x === end.x || start.y === end.y) return;
              if (updateAreas([...areas, bounds(start, end)])) event.currentTarget.reset();
            }}
          >
            {['X1', 'Y1', 'X2', 'Y2'].map((name) => (
              <label className="w-16" key={name}>
                {name} %
                <input
                  name={name}
                  className={inputSmClass}
                  type="number"
                  min="0"
                  max="100"
                  required
                  disabled={disabled}
                />
              </label>
            ))}
            <button type="submit" className={btnSmSecondary} disabled={disabled || !!drag}>
              {t('common.add')}
            </button>
          </form>
        </details>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <button
            type="button"
            className={btnSmSecondary}
            disabled={disabled}
            onClick={() => dialog.current?.close()}
          >
            {t('common.cancel')}
          </button>
          <button
            type="button"
            className={btnSmSecondary}
            disabled={disabled || !!drag || !areas.length}
            onClick={() => updateAreas(areas.slice(0, -1))}
          >
            {t('editor.undo')}
          </button>
          <button
            type="button"
            className={btnSmSuccess}
            disabled={disabled || !!drag || !areas.length}
            onClick={save}
          >
            {labels.saveCopy} · PNG
          </button>
          {errorKey !== 'open' && error}
        </div>
      </dialog>
    </>
  );
}

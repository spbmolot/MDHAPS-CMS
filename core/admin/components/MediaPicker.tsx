'use client';

import { useEffect, useState } from 'react';
import { Images, Upload, X } from 'lucide-react';
import { apiFetch } from '@/lib/api';
import type { ImageMetadata } from '@mdhaps/sdk';
import { mediaUrl, objectPosition, thumbnail } from '@/lib/media';
import { useT } from '@/lib/i18n';
import { useAccess } from '@/lib/access';
import { btnPrimary, btnSecondary, overlayClass } from '@/components/ui';

interface MediaItem extends ImageMetadata {
  id: string;
  filename: string;
  mime_type: string;
  url: string;
  alt_text: string | null;
}

interface MediaPickerProps {
  id: string;
  libraryOnly?: boolean;
  invalid?: boolean;
  value: string;
  required?: boolean;
  placeholder?: string;
  /** 'image' shows only images; 'file' shows everything */
  kind: 'image' | 'file';
  inputClass: string;
  onChange: (url: string | null) => void;
}

/** URL input plus a dialog that picks (or uploads) a file from the media library. */
export default function MediaPicker({
  id,
  libraryOnly = false,
  invalid,
  value,
  required,
  placeholder,
  kind,
  inputClass,
  onChange,
}: MediaPickerProps) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const { can } = useAccess();
  const isImage = kind === 'image' || /\.(png|jpe?g|gif|webp|svg|avif)$/i.test(value);

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap gap-2">
        <input
          id={id}
          aria-invalid={invalid || undefined}
          aria-describedby={invalid ? `${id}-error` : undefined}
          type="text"
          required={required}
          readOnly={libraryOnly}
          value={value}
          placeholder={placeholder ?? '/uploads/...'}
          onChange={(e) => onChange(e.target.value)}
          className={inputClass + ' min-w-0 basis-full sm:flex-1 sm:basis-44'}
        />
        {can('media:read') && (
          <button
            type="button"
            onClick={() => setOpen(true)}
            className={`${btnSecondary} shrink-0`}
          >
            <Images aria-hidden size={16} />
            {t('mediaPicker.choose')}
          </button>
        )}
        {value && (
          <button
            type="button"
            onClick={() => onChange(null)}
            className="shrink-0 px-2.5 text-muted hover:text-danger transition-colors"
            aria-label={t('mediaPicker.clearAria')}
          >
            <X className="w-4 h-4" />
          </button>
        )}
      </div>
      {value && isImage && (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={mediaUrl(value)}
          alt=""
          className="h-32 rounded-lg object-cover border border-border"
        />
      )}
      {open && can('media:read') && (
        <MediaDialog
          kind={kind}
          onClose={() => setOpen(false)}
          onSelect={(url) => {
            onChange(url);
            setOpen(false);
          }}
        />
      )}
    </div>
  );
}

function MediaDialog({
  kind,
  onClose,
  onSelect,
}: {
  kind: 'image' | 'file';
  onClose: () => void;
  onSelect: (url: string) => void;
}) {
  const t = useT();
  const [items, setItems] = useState<MediaItem[]>([]);
  const { canUpload } = useAccess();
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      setLoading(true);
      setError(null);
      const params = new URLSearchParams({ page: String(page), limit: '24' });
      if (kind === 'image') params.set('mime_type', 'image');
      try {
        const response = await apiFetch(`/api/media?${params}`);
        if (!response.ok) throw new Error(t('mediaPicker.loadError'));
        const data = await response.json();
        if (!cancelled) {
          setItems(data.items);
          setPages(data.pages || 1);
        }
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : t('mediaPicker.loadError'));
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    load();
    return () => {
      cancelled = true;
    };
  }, [kind, page, t]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  const upload = async (file: File) => {
    setUploading(true);
    setError(null);
    try {
      const body = new FormData();
      body.append('file', file);
      const response = await apiFetch('/api/media/upload', { method: 'POST', body });
      if (!response.ok) {
        const data = await response.json().catch(() => null);
        throw new Error(data?.detail || t('mediaPicker.uploadFailed'));
      }
      const media: MediaItem = await response.json();
      onSelect(media.url);
    } catch (err) {
      setError(err instanceof Error ? err.message : t('mediaPicker.uploadFailed'));
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className={overlayClass} onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label={t('mediaPicker.title')}
        className="w-full max-w-4xl max-h-[85dvh] flex flex-col bg-surface border border-border rounded-2xl shadow-pop"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border p-4 sm:p-5">
          <h2 className="text-lg font-semibold text-foreground">{t('mediaPicker.title')}</h2>
          <div className="flex items-center gap-2">
            {canUpload && (
              <label
                className={
                  btnPrimary + ' cursor-pointer focus-within:ring-2 focus-within:ring-ring'
                }
              >
                <Upload size={16} aria-hidden />
                {uploading ? t('mediaPicker.uploading') : t('mediaPicker.uploadNew')}
                <input
                  type="file"
                  className="sr-only"
                  accept={kind === 'image' ? 'image/*' : undefined}
                  disabled={uploading}
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    if (file) upload(file);
                    e.target.value = '';
                  }}
                />
              </label>
            )}
            <button
              type="button"
              onClick={onClose}
              aria-label={t('common.close')}
              className="p-2 rounded-lg text-muted hover:text-foreground hover:bg-foreground/5 transition-colors"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto p-4">
          {error && <p className="mb-4 text-sm text-danger">{error}</p>}
          {loading ? (
            <p className="text-muted">{t('mediaPicker.loading')}</p>
          ) : items.length === 0 ? (
            <p className="flex flex-col items-center gap-3 py-9 text-muted">
              <Images size={28} aria-hidden className="text-primary" />
              {t('mediaPicker.empty')}
            </p>
          ) : (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 md:grid-cols-5">
              {items.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => onSelect(item.url)}
                  title={item.filename}
                  aria-label={item.filename}
                  className="relative aspect-square overflow-hidden rounded-xl border border-border hover:border-primary bg-surface-muted transition-colors focus:outline-none focus:ring-2 focus:ring-ring"
                >
                  {item.mime_type.startsWith('image/') ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={thumbnail(item)}
                      style={{ objectPosition: objectPosition(item.focal_point) }}
                      alt={item.alt_text ?? ''}
                      className="w-full h-full object-cover"
                    />
                  ) : (
                    <span className="block p-2 text-xs text-muted break-all">{item.filename}</span>
                  )}
                </button>
              ))}
            </div>
          )}
        </div>

        {pages > 1 && (
          <div className="flex items-center justify-center gap-3 p-3 border-t border-border text-sm text-muted">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setPage(page - 1)}
              className="px-2 py-1 rounded-md hover:bg-foreground/5 hover:text-foreground transition-colors disabled:opacity-30"
            >
              {t('mediaPicker.prev')}
            </button>
            <span>
              {page} / {pages}
            </span>
            <button
              type="button"
              disabled={page >= pages}
              onClick={() => setPage(page + 1)}
              className="px-2 py-1 rounded-md hover:bg-foreground/5 hover:text-foreground transition-colors disabled:opacity-30"
            >
              {t('mediaPicker.next')}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

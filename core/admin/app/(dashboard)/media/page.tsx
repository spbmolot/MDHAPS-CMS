'use client';

import { Fragment, useEffect, useState, useRef } from 'react';
import {
  Check,
  CloudUpload,
  Copy,
  FileText,
  Folder,
  ImageIcon,
  Images,
  LayoutGrid,
  Trash2,
  Upload,
  Video,
  X,
} from 'lucide-react';
import {
  PageSearch,
  Pager,
  NoResults,
  useLibraryLabels,
  libraryTab,
  selectedTab,
  idleTab,
  totalLabel,
} from '@/components/LibraryControls';
import { apiFetch } from '@/lib/api';
import LibraryToolbar, { type Scope } from '@/components/media-library/LibraryToolbar';
import { libraryLabels } from '@/components/media-library/labels';
import type { FocalPoint, ImageMetadata } from '@mdhaps/sdk';
import FocalPointPicker from '@/components/FocalPointPicker';
import { mediaUrl, objectPosition, thumbnail } from '@/lib/media';
import { useAccess } from '@/lib/access';
import { useI18n } from '@/lib/i18n';
import type { I18nKey } from '@/lib/i18n';
import PluginActionButtons from '@/components/PluginActionButtons';
import ImagePalette from '@/components/media-library/ImagePalette';
import PhotoRedaction from '@/components/media-library/PhotoRedaction';
import Watermark from '@/components/media-library/Watermark';
import PhotoStudio from '@/components/media-library/PhotoStudio';
import {
  alertError,
  btnPrimary,
  btnSmSecondary,
  btnSmDanger,
  cardClass,
  checkboxClass,
  inputSmClass,
  pageDescriptionClass,
  pageTitleClass,
} from '@/components/ui';

interface Media extends ImageMetadata {
  id: string;
  uploaded_by: string | null;
  filename: string;
  mime_type: string;
  size: number;
  url: string;
  folder: string | null;
  alt_text: string | null;
  caption: string | null;
  created_at: string;
}

// Undefined means "follow the latest server value". Null explicitly clears a focus.
interface MediaCard extends Media {
  draftAlt?: string;
  draftFocus?: FocalPoint | null;
}

function withDraft(item: Media, alt?: string, focus?: FocalPoint | null): MediaCard {
  return {
    ...item,
    draftAlt: alt === (item.alt_text ?? '') ? undefined : alt,
    draftFocus:
      focus?.x === item.focal_point?.x && focus?.y === item.focal_point?.y ? undefined : focus,
  };
}

interface MediaListResponse {
  items: Media[];
  total: number;
  page: number;
  limit: number;
  pages: number;
  duplicate_groups: Record<string, { key: string; copies: number }>;
  collections: Record<string, string[]>;
}

const FILTER_KEYS: Record<'all' | 'image' | 'video' | 'document', I18nKey> = {
  all: 'media.filterAll',
  image: 'media.filterImage',
  video: 'media.filterVideo',
  document: 'media.filterDocument',
};

const filterIcons = { all: LayoutGrid, image: ImageIcon, video: Video, document: FileText };

function EmptyMedia() {
  return (
    <span aria-hidden className="relative mb-1 flex h-24 w-36 items-center justify-center">
      <span className="absolute start-3 h-16 w-16 -rotate-[16deg] rounded-xl border border-warning/10 bg-warning/15" />
      <span className="absolute end-3 h-16 w-16 rotate-[16deg] rounded-xl border border-success/10 bg-success/15" />
      <span className="relative rounded-xl border-4 border-surface bg-primary/[.12] p-4 text-primary shadow-card">
        <Images size={34} strokeWidth={1.5} />
      </span>
    </span>
  );
}

export default function MediaPage() {
  const { t, locale } = useI18n();
  const [media, setMedia] = useState<Media[]>([]);
  const { canEditMedia, canUpload } = useAccess();
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [selectedMedia, setSelectedMedia] = useState<MediaCard | null>(null);
  const altText = selectedMedia?.draftAlt ?? selectedMedia?.alt_text ?? '';
  const focalPoint =
    selectedMedia?.draftFocus === undefined
      ? (selectedMedia?.focal_point ?? null)
      : selectedMedia.draftFocus;
  const focusChanged = selectedMedia?.draftFocus !== undefined;
  const altChanged = selectedMedia?.draftAlt !== undefined;
  function setAltText(value: string) {
    setSelectedMedia((card) => card && withDraft(card, value, card.draftFocus));
  }
  const [altSaving, setAltSaving] = useState(false);
  const [altSaved, setAltSaved] = useState(false);
  const latestAlt = useRef({ mediaId: selectedMedia?.id, altText, altSaving });
  useEffect(() => {
    latestAlt.current = { mediaId: selectedMedia?.id, altText, altSaving };
  }, [selectedMedia?.id, altText, altSaving]);
  const [filter, setFilter] = useState<'all' | 'image' | 'video' | 'document'>('all');
  const fileInputRef = useRef<HTMLInputElement>(null);
  const selection = useRef<HTMLButtonElement>(null);
  const details = useRef<HTMLElement>(null);
  const requestId = useRef(0);
  const [query, setQuery] = useState('');
  const [total, setTotal] = useState<number | null>(null);
  const [dragging, setDragging] = useState(false);
  const labels = useLibraryLabels();
  const library = libraryLabels[locale];
  const [scope, setScope] = useState<Scope>(null);
  const [duplicates, setDuplicates] = useState(false);
  const [checked, setChecked] = useState<string[]>([]);
  const [groupRevision, setGroupRevision] = useState(0);
  const [working, setWorking] = useState(false);
  const [copies, setCopies] = useState<MediaListResponse['duplicate_groups']>({});
  const [collections, setCollections] = useState<MediaListResponse['collections']>({});
  const blocked = uploading || working || altSaving;
  const editable = media.filter(canEditMedia).map((item) => item.id);
  const groups = Array.from(new Set(Object.values(copies).map((row) => row.key)));
  const search = query.trim();

  function changeScope(next: Scope) {
    setError(null);
    setPage(1);
    setQuery('');
    setFilter('all');
    setScope(next);
    setDuplicates(false);
    setChecked([]);
    setGroupRevision((n) => n + 1);
  }

  const fetchMedia = async () => {
    const id = ++requestId.current;
    setLoading(true);
    setLoadError(null);

    try {
      const params = new URLSearchParams({
        page: page.toString(),
        limit: '20',
      });
      if (filter !== 'all') {
        params.set('mime_type', filter);
      }
      if (search) params.set('q', search.slice(0, 255));
      if (scope) params.set(scope.kind, scope.name);
      if (duplicates) params.set('duplicates', 'true');

      const response = await apiFetch(`/api/media?${params}`);

      if (!response.ok) {
        throw new Error(t('media.fetchError'));
      }

      const data: MediaListResponse = await response.json();
      if (id !== requestId.current) return;
      if (page > Math.max(1, data.pages)) {
        setPage(Math.max(1, data.pages));
        return;
      }
      setTotal(data.total);
      setMedia(data.items);
      setCopies(data.duplicate_groups || {});
      setCollections(data.collections || {});
      setChecked((old) =>
        old.filter((id) => data.items.some((item) => item.id === id && canEditMedia(item)))
      );
      setSelectedMedia((old) => {
        if (!old) return null;
        const fresh = data.items.find((item) => item.id === old.id);
        if (fresh) return withDraft(fresh, old.draftAlt, old.draftFocus);
        return old.draftAlt !== undefined || old.draftFocus !== undefined ? old : null;
      });
      setTotalPages(data.pages);
    } catch (err) {
      if (id !== requestId.current) return;
      setMedia([]);
      setTotal(null);
      setTotalPages(1);
      setChecked([]);
      setLoadError(err instanceof Error ? err.message : t('media.loadError'));
    } finally {
      if (id === requestId.current) setLoading(false);
    }
  };

  useEffect(() => {
    const timer = window.setTimeout(() => void fetchMedia(), search ? 200 : 0);
    return () => {
      window.clearTimeout(timer);
      requestId.current++;
    };
  }, [page, filter, search, scope, duplicates, groupRevision]);

  useEffect(() => {
    if (selectedMedia?.id && window.matchMedia('(max-width: 1279px)').matches) {
      details.current?.focus({ preventScroll: true });
      details.current?.scrollIntoView({ block: 'start' });
    }
  }, [selectedMedia?.id]);

  // The upload response can precede WebP generation. Poll only a newly
  // selected raster without previews and keep unsaved fields untouched.
  useEffect(() => {
    if (!selectedMedia?.width || selectedMedia.variants?.length) return;
    const { id } = selectedMedia;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;
    let attempts = 0;
    async function refreshVariants() {
      try {
        const response = await apiFetch(`/api/media/${id}`);
        if (cancelled || !response.ok) return;
        const { variants }: Media = await response.json();
        if (cancelled) return;
        if (variants?.length) {
          setSelectedMedia((current) => (current?.id === id ? { ...current, variants } : current));
          setMedia((items) => items.map((item) => (item.id === id ? { ...item, variants } : item)));
        } else if (++attempts < 4) {
          timer = setTimeout(refreshVariants, 1000 * attempts);
        }
      } catch {
        // The original remains available without a preview.
      }
    }
    timer = setTimeout(refreshVariants, 750);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [selectedMedia?.id, selectedMedia?.variants?.length]);

  async function uploadFile(file: File) {
    const formData = new FormData();
    formData.append('file', file);
    if (scope?.name)
      formData.append(scope.kind === 'folder' ? 'library_folder' : 'collection', scope.name);

    const response = await apiFetch('/api/media/upload', {
      method: 'POST',
      body: formData,
    });
    const data = await response.json();
    if (!response.ok || !data?.id) {
      throw new Error(data.detail || t('media.uploadError'));
    }
  }

  const handleUpload = async (files: FileList | null) => {
    if (!canUpload || blocked || !files || files.length === 0) return;

    setUploading(true);
    setError(null);

    try {
      for (const file of Array.from(files)) {
        await uploadFile(file);
      }

      changeScope(scope);
    } catch (err) {
      // Some earlier files in a multi-file upload may already have been committed.
      setGroupRevision((n) => n + 1);
      setError(err instanceof Error ? err.message : t('media.uploadFailed'));
    } finally {
      setUploading(false);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm(t('media.confirmDelete'))) return;

    setWorking(true);
    try {
      const response = await apiFetch(`/api/media/${id}`, {
        method: 'DELETE',
      });

      if (!response.ok) {
        throw new Error(t('media.deleteError'));
      }

      setSelectedMedia((current) => (current?.id === id ? null : current));
      setGroupRevision((n) => n + 1);
    } catch (err) {
      alert(err instanceof Error ? err.message : t('media.deleteFailed'));
    } finally {
      setWorking(false);
    }
  };

  const selectMedia = (item: Media | null) => {
    if (blocked) return;
    setSelectedMedia(item);
    setAltSaved(false);
  };

  const saveMetadata = async () => {
    if (!selectedMedia) return;
    setAltSaving(true);
    setAltSaved(false);
    setError(null);
    try {
      const response = await apiFetch(`/api/media/${selectedMedia.id}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          alt_text: selectedMedia.draftAlt,
          focal_point: selectedMedia.draftFocus,
        }),
      });
      if (!response.ok) {
        throw new Error(t('media.metadataSaveError'));
      }
      const updated: Media = await response.json();
      setSelectedMedia(updated);
      setMedia((prev) => prev.map((m) => (m.id === updated.id ? updated : m)));
      setAltSaved(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : t('media.metadataSaveError'));
    } finally {
      setAltSaving(false);
    }
  };

  const formatFileSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  const isImage = (mimeType: string) => mimeType.startsWith('image/');
  const isVideo = (mimeType: string) => mimeType.startsWith('video/');

  const getMediaUrl = (media: Media) => mediaUrl(media.url);
  const copyProps =
    canUpload && selectedMedia
      ? {
          photo: selectedMedia,
          url: getMediaUrl(selectedMedia),
          disabled: blocked || loading,
          setWorking,
          upload: uploadFile,
          refresh: () => setGroupRevision((n) => n + 1),
        }
      : null;

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className={pageTitleClass}>{t('media.title')}</h1>
            {!loading && total !== null && (
              <span className={totalLabel}>{total.toLocaleString(locale)}</span>
            )}
          </div>
          <p className={pageDescriptionClass}>{t('media.subtitle')}</p>
        </div>
        {canUpload && (
          <div>
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept="image/*,video/*,application/pdf"
              onChange={(e) => handleUpload(e.target.files)}
              className="hidden"
              aria-label={t('media.uploadAria')}
            />
            <button
              onClick={() => fileInputRef.current?.click()}
              disabled={blocked}
              className={btnPrimary}
            >
              <Upload size={17} aria-hidden />
              {uploading ? t('media.uploading') : t('media.uploadFiles')}
            </button>
          </div>
        )}
      </div>
      {(error || loadError) && (
        <div role="alert" className={`mb-6 ${alertError}`}>
          {error || loadError}
        </div>
      )}

      <div className="flex flex-col-reverse items-start gap-5 xl:flex-row">
        <div className={`${cardClass} w-full min-w-0 flex-1 overflow-hidden`}>
          <div className="flex flex-wrap items-center justify-between gap-x-5 gap-y-1 border-b border-border px-4 sm:px-6">
            <div
              role="group"
              aria-label={t('media.filterAria')}
              className="grid w-full min-w-0 grid-cols-2 gap-x-1 sm:flex sm:w-auto sm:flex-wrap sm:gap-x-4"
            >
              {(['all', 'image', 'video', 'document'] as const).map((type) => {
                const Icon = filterIcons[type];
                return (
                  <button
                    key={type}
                    type="button"
                    disabled={blocked}
                    onClick={() => {
                      setChecked([]);
                      setFilter(type);
                      setPage(1);
                    }}
                    aria-pressed={filter === type}
                    className={`${libraryTab} max-sm:!gap-1 max-sm:!px-0 max-sm:!py-3 max-sm:!text-[13px] ${filter === type ? selectedTab : idleTab}`}
                  >
                    <Icon size={16} className="shrink-0" aria-hidden />
                    {t(FILTER_KEYS[type])}
                  </button>
                );
              })}
            </div>
            <div className="mb-3 flex w-full sm:my-3 sm:w-auto sm:flex-1 sm:justify-end">
              <PageSearch
                query={query}
                label={library.search}
                disabled={blocked}
                onChange={(value) => {
                  const next = value.slice(0, 255);
                  if (next.trim() !== search) setLoading(true);
                  setQuery(next);
                  setChecked([]);
                  setPage(1);
                }}
              />
            </div>
          </div>

          <LibraryToolbar
            scope={scope}
            changeScope={changeScope}
            duplicates={duplicates}
            setDuplicates={(value) => {
              setPage(1);
              setChecked([]);
              setDuplicates(value);
            }}
            selected={checked}
            setSelected={setChecked}
            editable={editable}
            busy={working}
            setBusy={setWorking}
            disabled={loading || uploading || altSaving}
            revision={groupRevision}
            reload={() => setGroupRevision((n) => n + 1)}
          />

          <div className="p-4 sm:p-6">
            {canUpload && (
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                onDragOver={(event) => {
                  event.preventDefault();
                  if (!uploading && event.dataTransfer.types.includes('Files')) setDragging(true);
                }}
                onDragLeave={() => setDragging(false)}
                onDrop={(event) => {
                  event.preventDefault();
                  setDragging(false);
                  void handleUpload(event.dataTransfer.files);
                }}
                disabled={blocked}
                className={`flex w-full flex-wrap items-center justify-center gap-x-3 gap-y-1 rounded-xl border border-dashed px-4 py-5 text-sm transition-colors disabled:cursor-wait
                  ${dragging ? 'border-primary bg-primary/10' : 'border-primary/40 bg-primary/[.035] hover:border-primary hover:bg-primary/5'}`}
              >
                <CloudUpload size={22} aria-hidden className="pointer-events-none text-primary" />
                <span className="pointer-events-none font-semibold text-primary">
                  {uploading ? t('media.uploading') : labels.drop}
                </span>
                <span className="pointer-events-none text-xs text-muted">
                  {t('media.filterImage')} · {t('media.filterVideo')} · PDF
                </span>
              </button>
            )}
            {loading ? (
              <div role="status" className="py-12 text-center text-sm text-muted">
                {t('common.loading')}
              </div>
            ) : media.length === 0 && (search || duplicates || !!scope || filter !== 'all') ? (
              !loadError && <NoResults label={library.empty} />
            ) : media.length === 0 && !loadError ? (
              <div className="flex flex-col items-center gap-2 py-14 text-center sm:py-20">
                <EmptyMedia />
                <p className="font-semibold">{t('media.empty')}</p>
                {canUpload && (
                  <button
                    onClick={() => fileInputRef.current?.click()}
                    disabled={blocked}
                    className="text-sm font-medium text-primary hover:underline"
                  >
                    {t('media.emptyCta')}
                  </button>
                )}
              </div>
            ) : (
              <div
                className={`grid grid-cols-[repeat(auto-fill,minmax(min(100%,8rem),1fr))] gap-3 sm:grid-cols-[repeat(auto-fill,minmax(min(100%,11rem),1fr))] sm:gap-4 ${canUpload ? 'mt-5' : ''}`}
              >
                {media.map((item) => {
                  const selected = selectedMedia?.id === item.id;
                  const marked = checked.includes(item.id);
                  const duplicate = copies[item.id];
                  return (
                    <div key={item.id} className="relative min-w-0">
                      <button
                        type="button"
                        aria-label={item.filename}
                        title={item.filename}
                        aria-pressed={selected}
                        ref={selected ? selection : undefined}
                        disabled={blocked}
                        onClick={() => selectMedia(item)}
                        className={`h-full w-full min-w-0 overflow-hidden rounded-xl border bg-surface text-start align-top transition-colors hover:border-primary focus-visible:ring-2 focus-visible:ring-ring ${selected || marked ? 'border-primary ring-2 ring-primary/20' : 'border-border'}`}
                      >
                        <span className="relative flex aspect-[4/3] items-center justify-center overflow-hidden bg-surface-muted">
                          {isImage(item.mime_type) ? (
                            <img
                              src={thumbnail(item)}
                              style={{ objectPosition: objectPosition(item.focal_point) }}
                              alt={item.alt_text || item.filename}
                              className="h-full w-full object-cover"
                            />
                          ) : isVideo(item.mime_type) ? (
                            <Video size={34} className="text-primary" />
                          ) : (
                            <FileText size={34} className="text-muted" />
                          )}
                          {selected && (
                            <span className="absolute end-2 top-2 rounded-full bg-primary p-1 text-primary-foreground">
                              <Check aria-hidden size={15} />
                            </span>
                          )}
                        </span>
                        {duplicate && (
                          <span
                            data-testid="library-copy"
                            className="mx-2 mt-2 block rounded-md bg-primary/10 px-2 py-1 text-xs text-primary"
                          >
                            #{groups.indexOf(duplicate.key) + 1} · {library.copies}{' '}
                            {duplicate.copies}
                          </span>
                        )}
                        <span className="block truncate px-3 pt-2.5 text-sm font-semibold">
                          {item.filename}
                        </span>
                        {item.folder && (
                          <span className="mt-1 flex items-center gap-1 px-3 text-xs text-muted">
                            <Folder size={12} aria-hidden />
                            <span className="truncate">{item.folder}</span>
                          </span>
                        )}
                        <span className="mt-1 flex flex-wrap justify-between gap-1 px-3 pb-3 text-xs text-muted">
                          <span>{formatFileSize(item.size)}</span>
                          {item.width && item.height ? (
                            <span dir="ltr">
                              {item.width} × {item.height}
                            </span>
                          ) : null}
                        </span>
                      </button>
                      {canEditMedia(item) && (
                        <label className="absolute start-2 top-2 grid size-8 cursor-pointer place-items-center rounded-lg border border-border bg-surface/95 shadow-sm">
                          <input
                            type="checkbox"
                            data-testid={'library-check-' + item.id}
                            aria-label={library.select + ' ' + item.filename}
                            checked={marked}
                            disabled={blocked}
                            className={checkboxClass}
                            onChange={() =>
                              setChecked((old) =>
                                old.includes(item.id)
                                  ? old.filter((id) => id !== item.id)
                                  : [...old, item.id]
                              )
                            }
                          />
                        </label>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
          <Pager
            page={page}
            pages={totalPages}
            setPage={(next) => {
              if (!blocked) {
                setChecked([]);
                setPage(next);
              }
            }}
          />
        </div>

        {selectedMedia && (
          <aside
            ref={details}
            tabIndex={-1}
            aria-label={selectedMedia.filename}
            className={`w-full min-w-0 shrink-0 scroll-mt-24 xl:w-80 ${cardClass} h-fit p-4 sm:p-5`}
          >
            <div className="mb-4 flex items-center justify-between gap-3 border-b border-border pb-3">
              <h2 className="truncate font-semibold" title={selectedMedia.filename}>
                {selectedMedia.filename}
              </h2>
              <button
                type="button"
                aria-label={t('common.close')}
                disabled={blocked}
                onClick={() => {
                  selection.current?.focus();
                  selectMedia(null);
                }}
                className="shrink-0 rounded-lg p-1.5 text-muted hover:bg-surface-muted hover:text-foreground"
              >
                <X size={17} />
              </button>
            </div>
            {isImage(selectedMedia.mime_type) && canEditMedia(selectedMedia) ? (
              <FocalPointPicker
                src={getMediaUrl(selectedMedia)}
                alt={selectedMedia.alt_text || selectedMedia.filename}
                value={focalPoint}
                disabled={blocked}
                onChange={(point) => {
                  setSelectedMedia((card) => card && withDraft(card, card.draftAlt, point));
                  setAltSaved(false);
                }}
              />
            ) : (
              <div className="aspect-video bg-surface-muted rounded-lg overflow-hidden mb-4 border border-border/60">
                {isImage(selectedMedia.mime_type) ? (
                  <img
                    src={getMediaUrl(selectedMedia)}
                    alt={selectedMedia.alt_text || selectedMedia.filename}
                    className="w-full h-full object-contain"
                  />
                ) : isVideo(selectedMedia.mime_type) ? (
                  <video src={getMediaUrl(selectedMedia)} controls className="w-full h-full" />
                ) : (
                  <div className="w-full h-full flex items-center justify-center">
                    <FileText className="w-16 h-16 text-muted/50" />
                  </div>
                )}
              </div>
            )}

            <div className="space-y-1.5 break-words rounded-xl bg-surface-muted/60 p-3 text-xs leading-relaxed text-muted">
              <p className="flex items-center gap-2">
                <Folder size={14} aria-hidden className="shrink-0" />
                {selectedMedia.folder || library.root}
              </p>
              {collections[selectedMedia.id]?.map((name) => (
                <p key={name} className="flex items-center gap-2">
                  <Images size={14} aria-hidden className="shrink-0" />
                  {name}
                </p>
              ))}
              <p>
                {t('media.typeLabel')}: {selectedMedia.mime_type}
              </p>
              <p>
                {t('media.sizeLabel')}: {formatFileSize(selectedMedia.size)}
              </p>
              {selectedMedia.width && selectedMedia.height && (
                <p>
                  {t('media.dimensionsLabel')}: {selectedMedia.width} × {selectedMedia.height}
                </p>
              )}
              {selectedMedia.variants?.length > 0 && (
                <div className="flex flex-wrap gap-x-2">
                  <span>WebP</span>
                  {selectedMedia.variants.map((image) => (
                    <a
                      key={image.url}
                      href={mediaUrl(image.url)}
                      target="_blank"
                      rel="noreferrer"
                      className="text-primary hover:underline"
                      title={formatFileSize(image.size)}
                    >
                      {image.width} × {image.height}
                    </a>
                  ))}
                </div>
              )}
              <p>
                {t('media.uploadedLabel')}:{' '}
                {new Date(selectedMedia.created_at).toLocaleDateString(locale)}
              </p>
            </div>

            {isImage(selectedMedia.mime_type) && canEditMedia(selectedMedia) && (
              <div className="mt-4">
                <label htmlFor="media-alt-text" className="block text-sm text-foreground/80 mb-1.5">
                  {t('media.altTextLabel')}
                </label>
                <input
                  id="media-alt-text"
                  type="text"
                  disabled={blocked}
                  value={altText}
                  onChange={(e) => {
                    setAltText(e.target.value);
                    setAltSaved(false);
                  }}
                  className={inputSmClass}
                  placeholder={t('media.altTextPlaceholder')}
                />
                <div className="mt-2 flex flex-wrap items-center gap-2">
                  <button
                    onClick={saveMetadata}
                    disabled={blocked || (!altChanged && !focusChanged)}
                    className={btnSmSecondary}
                  >
                    {altSaving ? t('common.saving') : t('common.save')}
                  </button>
                  {copyProps && (
                    <Fragment key={'copies-' + selectedMedia.id}>
                      <PhotoStudio {...copyProps} focus={focalPoint} />
                      <Watermark {...copyProps} />
                      <PhotoRedaction {...copyProps} />
                    </Fragment>
                  )}
                  {/* Fills the input only — saving is the separate button above */}
                  <PluginActionButtons
                    key={selectedMedia.id}
                    placement="media-library"
                    buildPayload={() => ({
                      // The plugin host downloads this URL itself, so it must be
                      // absolute: in production API_URL is "" and getMediaUrl is
                      // relative. The admin origin is right there because the
                      // production setup serves admin, API and uploads behind one
                      // nginx domain — the host must be able to reach that domain.
                      url: new URL(getMediaUrl(selectedMedia), window.location.origin).href,
                    })}
                    onResult={(data) => {
                      if (latestAlt.current.mediaId !== selectedMedia.id) return;
                      if (latestAlt.current.altText !== altText || latestAlt.current.altSaving) {
                        setError(t('assistant.stale'));
                        return;
                      }
                      if (typeof data.alt === 'string' && data.alt) {
                        setAltText(data.alt);
                        setAltSaved(false);
                      }
                    }}
                  />
                  {altSaved && (
                    <span role="status" className="text-sm text-success">
                      {t('media.altSaved')}
                    </span>
                  )}
                </div>
              </div>
            )}

            {isImage(selectedMedia.mime_type) && (
              <ImagePalette
                key={selectedMedia.id}
                url={getMediaUrl(selectedMedia)}
                disabled={blocked}
              />
            )}

            <div className="mt-4 space-y-2">
              <input
                type="text"
                value={getMediaUrl(selectedMedia)}
                readOnly
                aria-label={t('media.urlAria')}
                className={`${inputSmClass} font-mono text-xs`}
              />
              <button
                onClick={() => navigator.clipboard.writeText(getMediaUrl(selectedMedia))}
                className={`${btnSmSecondary} w-full`}
              >
                <Copy size={15} aria-hidden />
                {t('media.copyUrl')}
              </button>
              {canEditMedia(selectedMedia) && (
                <button
                  onClick={() => handleDelete(selectedMedia.id)}
                  className={btnSmDanger + ' w-full'}
                  disabled={blocked}
                >
                  <Trash2 size={15} aria-hidden />
                  {t('common.delete')}
                </button>
              )}
            </div>
          </aside>
        )}
      </div>
    </div>
  );
}

'use client';

import { useEffect, useState } from 'react';
import { useAccess } from '@/lib/access';
import { apiFetch } from '@/lib/api';
import { parseApiErrorResponse } from '@/lib/apiError';
import { useT } from '@/lib/i18n';
import { BookOpen, ChevronDown, CopyPlus, Save, Trash2 } from 'lucide-react';
import { alertWarning, btnSm, btnSmDanger, btnSmSecondary } from '@/components/ui';

type Section = { id: string; name: string; block: Record<string, unknown>; valid: boolean };
type Support = { theme: string; pageBlocks: string[]; reservedSlugs: string[]; locales: string[] };
const control =
  'min-w-0 max-w-full flex-auto rounded-lg border border-border-strong bg-surface px-3 py-2 text-sm focus:border-primary focus:ring-2 focus:ring-ring disabled:opacity-50';

// The slug and block controls share one request per mount or window focus.
let loading: Promise<Support | null> | undefined;
function useThemeSupport() {
  const [support, setSupport] = useState<Support | null>();
  useEffect(() => {
    let active = true;
    const refresh = async () => {
      loading ??= apiFetch('/api/themes/blocks', { cache: 'no-store' })
        .then((response) => (response.ok ? response.json() : null))
        .catch(() => null)
        .finally(() => {
          loading = undefined;
        });
      const data = await loading;
      if (active) setSupport(data);
    };
    void refresh();
    window.addEventListener('focus', refresh);
    return () => {
      active = false;
      window.removeEventListener('focus', refresh);
    };
  }, []);
  return support;
}

export function ReservedSlug({ slug }: { slug: string }) {
  const support = useThemeSupport();
  const t = useT();
  if (!support?.reservedSlugs?.includes(slug)) return null;
  return (
    <p role="alert" data-testid="reserved-slug" className={alertWarning + ' mt-2'}>
      {t('appearance.reservedSlug', { theme: support.theme, slug })}
    </p>
  );
}

export default function SectionLibrary({
  items,
  insert,
  full,
  readOnly,
  sourceIndex,
  accepts,
}: {
  items: unknown[];
  insert: (item: unknown) => void;
  full: boolean;
  readOnly: boolean;
  /** The visual editor selects its source on the canvas. The form uses the dropdown. */
  sourceIndex?: number;
  accepts?: (item: unknown) => boolean;
}) {
  const { can } = useAccess();
  const t = useT();
  const support = useThemeSupport();
  const [sections, setSections] = useState<Section[]>([]);
  const [id, setId] = useState('');
  const [source, setSource] = useState('0');
  const [name, setName] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const selected = sections.find((s) => s.id === id);
  const valid = selected?.valid && (!accepts || accepts(selected.block));
  const sourceBlock = items[sourceIndex ?? Number(source)];
  const saveable = !!sourceBlock && (!accepts || accepts(sourceBlock));
  const kinds = items.map((item) => String((item as { type?: string } | null)?.type ?? '?'));
  const unsupported = kinds.flatMap((kind, index) =>
    support && !support.pageBlocks.includes(kind) ? [`#${index + 1} ${kind}`] : []
  );

  async function library(method: 'GET' | 'POST' | 'DELETE') {
    if (busy) return;
    if (method === 'DELETE' && !window.confirm(t('library.confirm'))) return;
    setBusy(true);
    setError('');
    try {
      const response = await apiFetch('/api/sections' + (method === 'DELETE' ? '/' + id : ''), {
        method,
        ...(method === 'POST' && {
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name, block: sourceBlock }),
        }),
      });
      if (!response.ok) {
        setError((await parseApiErrorResponse(response, t('library.failed'))).message);
      } else if (method === 'DELETE') {
        setSections(sections.filter((section) => section.id !== id));
        setId('');
      } else if (method === 'POST') {
        const created: Section = await response.json();
        setSections([...sections, created]);
        setId(created.id);
        setName('');
      } else {
        setSections(await response.json());
      }
    } catch {
      setError(t('library.failed'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      {support === null && <p role="alert">{t('library.failed')}</p>}
      {support && unsupported.length > 0 && (
        <p role="alert" className="rounded border border-danger p-3 text-sm text-danger">
          {t('library.warning', { theme: support.theme, blocks: unsupported.join(', ') })}
        </p>
      )}
      {!readOnly && (
        <details
          data-testid="sections"
          className="group rounded-xl border border-border bg-surface-muted/40 p-3.5 text-sm"
          onToggle={(e) => {
            if (e.currentTarget.open) void library('GET');
          }}
        >
          <summary className="flex cursor-pointer list-none items-center gap-2 font-semibold [&::-webkit-details-marker]:hidden">
            <BookOpen aria-hidden size={16} className="text-primary" /> {t('library.title')}
            <ChevronDown
              size={16}
              aria-hidden
              className="ms-auto text-muted transition-transform group-open:rotate-180"
            />
          </summary>
          <fieldset disabled={busy} className="mt-3 min-w-0 space-y-2">
            <div className="flex flex-wrap gap-2">
              <select
                aria-label={t('library.title')}
                className={control}
                value={id}
                onChange={(e) => setId(e.target.value)}
              >
                <option value="">{t('library.select')}</option>
                {sections.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} ({String(s.block.type)})
                  </option>
                ))}
              </select>
              <button
                type="button"
                className={btnSm + ' bg-primary text-primary-foreground hover:bg-primary-hover'}
                disabled={!valid || full}
                onClick={() => selected && insert(structuredClone(selected.block))}
              >
                <CopyPlus size={15} aria-hidden /> {t('library.insert')}
              </button>
              {can('content:delete') && selected && (
                <button type="button" className={btnSmDanger} onClick={() => library('DELETE')}>
                  <Trash2 size={15} aria-hidden />
                  {t('common.delete')}
                </button>
              )}
            </div>
            {selected && !valid && <p role="alert">{t('library.outdated')}</p>}
            {can('content:write') && items.length > 0 && (
              <div className="flex flex-wrap gap-2">
                <select
                  aria-label={t('library.source')}
                  className={control}
                  value={sourceIndex ?? source}
                  disabled={sourceIndex !== undefined}
                  onChange={(e) => setSource(e.target.value)}
                >
                  {kinds.map((kind, index) => (
                    <option key={index} value={index}>
                      #{index + 1} {kind}
                    </option>
                  ))}
                </select>
                <input
                  className={control}
                  maxLength={100}
                  aria-label={t('library.name')}
                  placeholder={t('library.name')}
                  value={name}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') e.preventDefault();
                  }}
                  onChange={(e) => setName(e.target.value)}
                />
                <button
                  type="button"
                  className={btnSmSecondary}
                  disabled={!name.trim() || !saveable}
                  onClick={() => library('POST')}
                >
                  <Save size={15} aria-hidden />
                  {t('common.save')}
                </button>
              </div>
            )}
            {error && (
              <p role="alert" className="text-danger">
                {error}
              </p>
            )}
          </fieldset>
        </details>
      )}
    </>
  );
}

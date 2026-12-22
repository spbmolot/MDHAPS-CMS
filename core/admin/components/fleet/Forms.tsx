'use client';

import { useEffect, useRef, useState, type ReactNode } from 'react';
import { Check, ChevronRight, LoaderCircle, Palette, Plus, X } from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import MediaPicker from '@/components/MediaPicker';
import {
  alertError,
  btnPrimary,
  btnSecondary,
  helpTextClass,
  inputClass,
  labelClass,
} from '@/components/ui';
import { labels } from './labels';
import { AgencyMark, brandChanged } from './Identity';
import { type Brand, type Site, type SiteTemplate } from './types';
import { request, type FleetState } from './useFleet';

function Dialog({
  title,
  close,
  state,
  children,
}: {
  title: string;
  close: () => void;
  state: FleetState;
  children: ReactNode;
}) {
  const { t } = useI18n();
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    const overflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => {
      dialog.close();
      document.body.style.overflow = overflow;
    };
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={(e) => {
        e.preventDefault();
        if (!state.locked && !ref.current?.querySelector('[role="dialog"]')) close();
      }}
      className="m-auto w-[min(94vw,570px)] max-h-[92dvh] rounded-2xl bg-surface text-foreground shadow-pop backdrop:bg-black/40 backdrop:backdrop-blur-sm"
    >
      <div className="flex items-center justify-between gap-2 border-b border-border px-5 py-4 sm:px-6">
        <h2 className="text-xl font-semibold tracking-tight">{title}</h2>
        <button
          type="button"
          disabled={!!state.locked}
          onClick={close}
          aria-label={t('common.close')}
          className="rounded-lg p-2 text-muted hover:bg-surface-muted"
        >
          <X size={19} />
        </button>
      </div>
      <div className="p-5 sm:p-6">
        {state.notice?.error && (
          <p role="alert" className={alertError + ' mb-4 break-words'}>
            {state.notice.text}
          </p>
        )}
        {children}
      </div>
    </dialog>
  );
}

// Schematic previews of the two included layouts, with no request to a client site.
export function TemplateArt({ template }: { template: SiteTemplate }) {
  return (
    <svg viewBox="0 0 220 110" className="w-full text-primary" aria-hidden>
      <rect x="0" y="0" width="220" height="110" rx="9" fill="var(--surface-muted)" />
      <rect x="12" y="9" width="196" height="140" rx="6" fill="var(--surface)" />
      <rect x="24" y="18" width="26" height="4" rx="2" fill="currentColor" />
      <path
        d="M142 20h14m5 0h16m5 0h13"
        stroke="var(--border-strong)"
        strokeWidth="3"
        strokeLinecap="round"
      />
      {template === 'studio' ? (
        <>
          <rect x="113" y="31" width="83" height="72" rx="2" fill="var(--brand-pale)" />
          <path d="M114 76 148 55 156 59 181 44 196 53V103H114Z" fill="var(--brand-light)" />
          <path d="M125 70 163 47V103H125Z" fill="var(--surface)" />
          <path d="M163 47 184 57V103H163Z" fill="currentColor" />
          <path d="M132 75 158 60V103H132Z" fill="var(--brand-mid)" />
          <path d="M132 84H158M145 68V103" stroke="var(--surface)" strokeWidth="1.5" />
          <path d="M24 47h54m-54 10h74" stroke="var(--fg)" strokeWidth="6" />
          <path d="M24 70h57m-57 5h40" stroke="var(--border-strong)" strokeWidth="2" />
          <path d="M24 90h36m-5-4 5 4-5 4" stroke="currentColor" strokeWidth="2" fill="none" />
        </>
      ) : (
        <>
          <rect x="24" y="31" width="172" height="43" rx="5" fill="var(--brand-pale)" />
          <path
            d="M35 44h72m-72 9h51"
            stroke="var(--brand-ink)"
            strokeWidth="5"
            strokeLinecap="round"
          />
          <rect x="33" y="61" width="25" height="5" rx="2.5" fill="currentColor" />
          <circle cx="154" cy="53" r="18" fill="var(--brand-light)" />
          <path
            d="M136 45l18 5 17-5v16l-17 5-18-5Z"
            fill="var(--surface)"
            stroke="currentColor"
            strokeWidth="2"
          />
          <path d="M154 50v16" stroke="currentColor" strokeWidth="1.5" />
          {[24, 83, 142].map((x) => (
            <g key={x}>
              <rect
                x={x}
                y="82"
                width="54"
                height="15"
                rx="3"
                fill="var(--brand-mid)"
                opacity=".45"
              />
              <rect x={x} y="102" width="34" height="3" rx="1.5" fill="var(--fg-muted)" />
            </g>
          ))}
        </>
      )}
    </svg>
  );
}

type ModalProps = { state: FleetState; close: () => void };
export function NewSite({ state, close, created }: { created: (id: string) => void } & ModalProps) {
  const { locale, t } = useI18n();
  const l = labels[locale];
  const [template, setTemplate] = useState<SiteTemplate>('default');
  const [name, setName] = useState('');
  const [customId, setId] = useState<string>();
  const id =
    customId ??
    name
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '-')
      .slice(0, 63)
      .replace(/^-|-$/g, '');
  const [domain, setDomain] = useState('');
  return (
    <Dialog title={l.newSite} state={state} close={close}>
      <form
        className="space-y-4"
        onSubmit={async (e) => {
          e.preventDefault();
          const site = await state.save(
            'create',
            () =>
              request<Site>('/api/fleet/sites', l.failed, {
                name: name.trim(),
                id,
                template,
                domain: domain.trim() || null,
              }),
            l.created
          );
          if (site) created(site.id);
        }}
      >
        <fieldset className="min-w-0 space-y-4" disabled={!!state.locked}>
          <legend className={labelClass}>{l.template}</legend>
          <div className="grid grid-cols-2 gap-3">
            {state.data?.templates.map((key) => (
              <button
                key={key}
                type="button"
                data-testid={'fleet-template-' + key}
                aria-pressed={key === template}
                onClick={() => setTemplate(key)}
                className={
                  'min-w-0 rounded-xl border p-2 text-start ' +
                  (key === template
                    ? 'border-primary bg-primary/5 ring-1 ring-primary'
                    : 'border-border hover:bg-surface-muted')
                }
              >
                <TemplateArt template={key} />
                <span className="mt-2 flex items-center justify-between gap-2 px-1 text-sm font-semibold">
                  {key === 'studio' ? l.studio : l.journal}
                  {key === template && <Check size={16} aria-hidden className="text-primary" />}
                </span>
                <span className="mt-1 block px-1 text-xs text-muted">
                  {key === 'studio' ? l.studioHint : l.journalHint}
                </span>
              </button>
            ))}
          </div>
          <label className="block">
            <span className={labelClass}>{t('settings.siteName')}</span>
            <input
              data-testid="fleet-name"
              className={inputClass}
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
              maxLength={100}
            />
          </label>
          <label className="block">
            <span className={labelClass}>{l.id}</span>
            <input
              className={inputClass + ' font-mono text-sm'}
              dir="ltr"
              value={id}
              placeholder="studio"
              autoCapitalize="none"
              spellCheck={false}
              onChange={(e) => setId(e.target.value.toLowerCase())}
              required
              maxLength={63}
              pattern="[a-z0-9](?:[a-z0-9\x2d]*[a-z0-9])?"
              data-testid="fleet-id"
            />
            <span className={helpTextClass}>{l.idHint}</span>
          </label>
          <label className="block">
            <span className={labelClass}>{l.domain}</span>
            <input
              dir="ltr"
              className={inputClass}
              value={domain}
              data-testid="fleet-create-domain"
              onChange={(e) => setDomain(e.target.value)}
              placeholder="studio.example.com"
              maxLength={253}
              autoCapitalize="none"
            />
          </label>
          <p className={helpTextClass}>{l.isolated}</p>
        </fieldset>
        <div className="flex flex-wrap justify-end gap-2">
          <button type="button" className={btnSecondary} onClick={close} disabled={!!state.locked}>
            {t('common.cancel')}
          </button>
          <button
            className={btnPrimary}
            type="submit"
            data-testid="fleet-submit"
            disabled={!!state.locked || !name.trim() || !id}
          >
            {state.locked ? (
              <LoaderCircle size={16} className="animate-spin" aria-hidden />
            ) : (
              <Plus size={16} aria-hidden />
            )}
            {state.locked ? t('common.creating') : l.newSite}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

export function BrandDialog({ state, close }: ModalProps) {
  const { locale, t } = useI18n();
  const l = labels[locale];
  const [draft, setDraft] = useState(state.data!.brand);
  const valid = /^#[a-fA-F0-9]{6}$/.test(draft.color);
  return (
    <Dialog title={l.brand} state={state} close={close}>
      <form
        className="space-y-4"
        onSubmit={async (e) => {
          e.preventDefault();
          const saved = await state.save(
            'brand',
            () => request<Brand>('/api/fleet/brand', l.failed, draft, 'PUT'),
            l.saved
          );
          if (saved) {
            window.dispatchEvent(new Event(brandChanged));
            close();
          }
        }}
      >
        <div className="flex min-w-0 items-center gap-2 rounded-xl border border-border bg-surface-muted p-4 font-bold">
          <AgencyMark brand={{ ...draft, color: valid ? draft.color : state.data!.brand.color }} />
          <ChevronRight size={15} className="shrink-0 text-muted rtl:rotate-180" aria-hidden />
          <span className="shrink-0 text-sm text-muted">{t('nav.sites')}</span>
        </div>
        <p className={helpTextClass}>{l.brandHelp}</p>
        <label className="block">
          <span className={labelClass}>{l.brandName}</span>
          <input
            className={inputClass}
            maxLength={100}
            required
            data-testid="fleet-brand-name"
            value={draft.name}
            onChange={(e) => setDraft({ ...draft, name: e.target.value })}
          />
        </label>
        <div>
          <label className={labelClass} htmlFor="brand-color">
            {l.brandColor}
          </label>
          <div className="flex items-center gap-3">
            <input
              type="color"
              className="h-11 w-14 shrink-0 cursor-pointer rounded-lg border border-border bg-surface p-1"
              aria-label={l.brandColor}
              value={valid ? draft.color : state.data!.brand.color}
              onChange={(e) => setDraft({ ...draft, color: e.target.value })}
            />
            <input
              id="brand-color"
              className={inputClass + ' font-mono'}
              dir="ltr"
              required
              data-testid="fleet-brand-color"
              maxLength={7}
              value={draft.color}
              onChange={(e) => setDraft({ ...draft, color: e.target.value })}
            />
          </div>
        </div>
        <div>
          <label className={labelClass} htmlFor="brand-logo">
            {l.logo}
          </label>
          <MediaPicker
            id="brand-logo"
            value={draft.logo_url || ''}
            kind="image"
            libraryOnly
            inputClass={inputClass}
            onChange={(logo_url) => setDraft({ ...draft, logo_url })}
          />
        </div>
        <div className="flex justify-end gap-2">
          <button className={btnSecondary} type="button" disabled={!!state.locked} onClick={close}>
            {t('common.cancel')}
          </button>
          <button
            className={btnPrimary}
            type="submit"
            data-testid="fleet-brand-save"
            disabled={!!state.locked || !valid || !draft.name.trim()}
          >
            <Palette size={16} aria-hidden />
            {state.locked ? t('common.saving') : t('common.save')}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

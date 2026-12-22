'use client';

import Link from 'next/link';
import { ArrowUpRight, Search, X } from 'lucide-react';
import { useEffect, useRef, useState, type ComponentType } from 'react';
import { useI18n, type I18nKey } from '@/lib/i18n';
import { workspaceLabels } from '@/lib/i18n/workspace';

export interface NavItem {
  href: string;
  labelKey: I18nKey;
  icon: ComponentType<{ className?: string }>;
}

/** Use the same permission-filtered routes as the sidebar. */
export function SectionFinder({ items }: { items: NavItem[] }) {
  const { locale, t } = useI18n();
  const labels = workspaceLabels(locale);
  const dialog = useRef<HTMLDialogElement>(null);
  const search = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState('');
  const [index, setIndex] = useState(0);
  const results = items.filter((item) =>
    t(item.labelKey).toLocaleLowerCase(locale).includes(query.trim().toLocaleLowerCase(locale))
  );
  const current = Math.min(index, results.length - 1);

  function open() {
    dialog.current?.showModal();
    search.current?.focus();
  }
  useEffect(() => {
    function shortcut(event: KeyboardEvent) {
      if (
        !(event.ctrlKey || event.metaKey) ||
        event.code !== 'KeyK' ||
        event.altKey ||
        event.shiftKey
      )
        return;
      if (
        event.target instanceof HTMLElement &&
        (event.target.isContentEditable ||
          event.target.closest('input, textarea, select, [inert], [role="dialog"], dialog'))
      )
        return;
      if (document.querySelector('dialog[open], [aria-modal="true"]')) return;
      event.preventDefault();
      open();
    }
    document.addEventListener('keydown', shortcut);
    return () => document.removeEventListener('keydown', shortcut);
  }, []);
  useEffect(() => {
    if (dialog.current?.open)
      document.getElementById('section-link-' + current)?.scrollIntoView({ block: 'nearest' });
  }, [current]);

  return (
    <>
      <button
        type="button"
        aria-label={labels.goTo}
        aria-haspopup="dialog"
        aria-keyshortcuts="Control+k Meta+k"
        onClick={open}
        className="inline-flex items-center gap-2 rounded-[10px] text-muted transition-colors hover:bg-surface-muted hover:text-foreground justify-center h-10 w-10 md:w-auto md:justify-start md:border md:border-border md:bg-background/70 md:px-3 md:text-[13px]"
      >
        <Search size={17} />
        <span className="hidden md:inline">{labels.goTo}</span>
        <kbd className="hidden lg:inline ms-4 text-[11px] border border-border bg-surface rounded-md font-sans px-1.5 py-0.5">
          Ctrl K
        </kbd>
      </button>
      <dialog
        ref={dialog}
        aria-label={labels.goTo}
        onClose={() => {
          setQuery('');
          setIndex(0);
        }}
        onClick={(event) => {
          if (event.target === dialog.current) dialog.current.close();
        }}
        className="w-[min(92vw,480px)] max-h-[84dvh] overflow-visible mx-auto my-auto rounded-2xl bg-surface text-foreground shadow-pop backdrop:bg-black/40 backdrop:backdrop-blur-[3px]"
      >
        <div>
          <div className="flex items-center gap-3 border-b border-border px-4 text-muted">
            <Search size={19} />
            <input
              ref={search}
              value={query}
              autoComplete="off"
              role="combobox"
              aria-autocomplete="list"
              aria-expanded
              aria-controls="section-results"
              aria-activedescendant={current >= 0 ? 'section-link-' + current : undefined}
              onChange={(event) => {
                setIndex(0);
                setQuery(event.target.value);
              }}
              onKeyDown={(event) => {
                if (!results.length || event.nativeEvent.isComposing) return;
                if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
                  event.preventDefault();
                  setIndex(
                    (current + results.length + (event.key === 'ArrowDown' ? 1 : -1)) %
                      results.length
                  );
                } else if (event.key === 'Enter') {
                  event.preventDefault();
                  document.getElementById('section-link-' + current)?.click();
                }
              }}
              className="min-w-0 flex-1 bg-transparent py-5 text-foreground outline-none placeholder:text-muted"
              placeholder={labels.goTo}
              aria-label={labels.goTo}
            />
            <button
              type="button"
              aria-label={t('common.close')}
              className="p-2 rounded-lg hover:bg-surface-muted"
              onClick={() => dialog.current?.close()}
            >
              <X size={17} />
            </button>
          </div>
          <div
            role="listbox"
            aria-label={labels.goTo}
            id="section-results"
            className="max-h-[min(54dvh,420px)] p-2 overflow-y-auto"
          >
            {results.map(({ href, labelKey, icon: Icon }, i) => (
              <Link
                key={href}
                href={href}
                id={'section-link-' + i}
                role="option"
                aria-selected={current === i}
                tabIndex={-1}
                onClick={() => dialog.current?.close()}
                onMouseMove={() => setIndex(i)}
                className={`flex items-center gap-3 rounded-xl px-3 py-3 text-sm font-medium ${current === i ? 'bg-primary/10 text-primary' : 'text-foreground'}`}
              >
                <Icon className="w-[18px] h-[18px]" />
                {t(labelKey)}
                {current === i && <ArrowUpRight size={16} className="ms-auto" />}
              </Link>
            ))}
          </div>
          {results.length === 0 && (
            <p role="status" className="p-5 text-center text-muted text-sm">
              {labels.empty}
            </p>
          )}
        </div>
      </dialog>
    </>
  );
}

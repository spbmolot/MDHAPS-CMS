'use client';

import { useEffect, useId, useRef, useState, type KeyboardEvent } from 'react';

import { locales, messages, nativeNames, type Locale } from './i18n';

export function LanguageMenu({
  active,
  value,
  disabled,
  onSelect,
}: {
  active: Locale[];
  value: Locale;
  disabled: boolean;
  onSelect: (locale: Locale) => void;
}) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const id = useId();

  useEffect(() => {
    if (!open) return;
    const selected = root.current?.querySelector<HTMLButtonElement>('[aria-selected="true"]');
    selected?.focus({ preventScroll: true });
    selected?.scrollIntoView({ block: 'nearest' });
    function outside(event: PointerEvent) {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    }
    document.addEventListener('pointerdown', outside);
    return () => document.removeEventListener('pointerdown', outside);
  }, [open]);

  function close() {
    setOpen(false);
    trigger.current?.focus({ preventScroll: true });
  }

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === 'Escape' && open) {
      event.preventDefault();
      close();
      return;
    }
    const options = Array.from(
      event.currentTarget.querySelectorAll<HTMLButtonElement>('[role="option"]')
    );
    const current = options.indexOf(event.target as HTMLButtonElement);
    const last = options.length - 1;
    let index;
    switch (event.key) {
      case 'ArrowUp':
        index = current <= 0 ? last : current - 1;
        break;
      case 'ArrowDown':
        index = current === last ? 0 : current + 1;
        break;
      case 'Home':
        index = 0;
        break;
      case 'End':
        index = last;
        break;
      default:
        return;
    }
    event.preventDefault();
    if (open) options[index]?.focus();
    else setOpen(true);
  }

  const label = messages[value].language;
  return (
    <div
      className="language"
      ref={root}
      onKeyDown={onKeyDown}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
      }}
    >
      <button
        type="button"
        ref={trigger}
        data-testid="studio-language"
        disabled={disabled}
        aria-label={label}
        aria-description={nativeNames[value]}
        title={label}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={open ? id : undefined}
        onClick={() => setOpen(!open)}
      >
        {value.toUpperCase()}
      </button>
      {open && (
        <div id={id} role="listbox" aria-label={label}>
          {locales
            .filter((code) => active.includes(code))
            .map((code) => (
              <button
                key={code}
                lang={code}
                type="button"
                role="option"
                tabIndex={-1}
                aria-selected={value === code}
                onClick={() => {
                  close();
                  onSelect(code);
                }}
              >
                <bdi>{nativeNames[code]}</bdi>
                {value === code && <span aria-hidden="true">✓</span>}
              </button>
            ))}
        </div>
      )}
    </div>
  );
}

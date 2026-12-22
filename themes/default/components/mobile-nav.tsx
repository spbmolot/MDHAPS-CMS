'use client';

import { useEffect, useRef, useState } from 'react';
import { usePathname } from 'next/navigation';
import { Menu, X } from 'lucide-react';
import { NavLinks, type MenuLink } from './nav-links';
import { SearchForm } from './search-form';
import type { Locale } from '@/lib/i18n/config';

interface MobileNavProps {
  locale: Locale;
  labels: {
    menu: string;
    closeMenu: string;
    ariaMain: string;
    blog: string;
    about: string;
  };
  search: {
    action: string;
    placeholder: string;
    ariaLabel: string;
  };
  menuLinks?: MenuLink[];
}

/**
 * Mobile navigation: a hamburger button (visible below md) that toggles a
 * drop-down panel with the navigation links and the search form.
 *
 * - closes on Escape (focus returns to the button) and after a navigation;
 * - the panel is hidden on md+ even if somehow left open, so the desktop
 *   search box is always the only visible one — no duplicate landmarks;
 * - the panel is only rendered while open, keeping it out of the
 *   accessibility tree when closed.
 */
export function MobileNav({ locale, labels, search, menuLinks }: MobileNavProps) {
  const [open, setOpen] = useState(false);
  const pathname = usePathname();
  const buttonRef = useRef<HTMLButtonElement>(null);

  // Close when the user navigates anywhere (client-side transitions)
  useEffect(() => {
    setOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setOpen(false);
        buttonRef.current?.focus();
      }
    };
    const onOutside = (event: Event) => {
      if (
        event.target instanceof Node &&
        !buttonRef.current?.contains(event.target) &&
        !document.getElementById('mobile-nav-panel')?.contains(event.target)
      )
        setOpen(false);
    };
    document.addEventListener('keydown', onKeyDown);
    document.addEventListener('pointerdown', onOutside);
    document.addEventListener('focusin', onOutside);
    return () => {
      document.removeEventListener('keydown', onKeyDown);
      document.removeEventListener('pointerdown', onOutside);
      document.removeEventListener('focusin', onOutside);
    };
  }, [open]);

  return (
    <>
      <button
        ref={buttonRef}
        type="button"
        aria-expanded={open}
        aria-controls="mobile-nav-panel"
        aria-label={open ? labels.closeMenu : labels.menu}
        onClick={() => setOpen((value) => !value)}
        className="header-tool md:hidden"
      >
        {open ? (
          <X className="h-[18px] w-[18px]" aria-hidden="true" />
        ) : (
          <Menu className="h-[18px] w-[18px]" aria-hidden="true" />
        )}
      </button>

      {open && (
        <div
          id="mobile-nav-panel"
          className="absolute inset-x-0 top-full max-h-[75dvh] overflow-auto border-b border-border bg-surface shadow-pop md:hidden"
        >
          <div className="shell space-y-3 py-5">
            <NavLinks
              locale={locale}
              labels={{ ariaMain: labels.ariaMain, blog: labels.blog, about: labels.about }}
              menuLinks={menuLinks}
              variant="vertical"
            />
            <div className="border-t border-border pt-3">
              <SearchForm {...search} className="w-full" />
            </div>
          </div>
        </div>
      )}
    </>
  );
}

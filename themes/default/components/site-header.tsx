import { AccentPicker } from './AccentPicker';
import { BrandMark } from './BrandMark';
import Link from 'next/link';
import { SearchForm } from './search-form';
import { ThemeToggle } from './theme-toggle';
import { NavLinks } from './nav-links';
import { MobileNav } from './mobile-nav';
import { LanguageSwitcher } from './language-switcher';
import { PreferenceError } from './preference-error';
import type { Locale } from '@/lib/i18n/config';
import { getRouting } from '@/lib/i18n/routing';
import type { Dictionary } from '@/lib/i18n/dictionaries/en';
import type { ThemeSettings } from '@/lib/site-settings';

interface SiteHeaderProps {
  locale: Locale;
  dict: Dictionary;
  settings?: ThemeSettings;
}

/**
 * Sticky translucent header. Server component: the interactive islands
 * (theme toggle, active-state nav links, mobile menu, language switcher)
 * are client components. Below md the navigation and the search form move
 * into the mobile menu behind the hamburger button; on md+ the desktop row
 * is shown. A sticky element is a positioned ancestor, so the mobile panel
 * anchors to the header's bottom edge.
 */
export async function SiteHeader({ locale, dict, settings }: SiteHeaderProps) {
  const { localizedHref } = await getRouting();
  const menuLinks = settings?.menus?.main;
  const siteName = settings?.siteName || 'MDHAPS';

  const searchStrings = {
    action: localizedHref(locale, '/search'),
    placeholder: dict.header.searchPlaceholder,
    ariaLabel: dict.header.searchAriaLabel,
  };

  return (
    <header className="sticky top-0 z-40 border-b border-border bg-background/95 backdrop-blur-lg">
      <div className="shell flex h-16 items-center gap-3 max-[350px]:gap-1 max-[350px]:px-3 sm:gap-5 md:h-[4.75rem] lg:gap-12">
        <Link
          href={localizedHref(locale, '/')}
          className="flex min-w-0 items-center gap-2 max-[350px]:gap-1 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <BrandMark className="size-8 shrink-0 sm:size-9" />
          <span className="truncate text-lg max-[350px]:text-sm font-extrabold tracking-[-0.05em] sm:text-xl">
            {siteName}
          </span>
        </Link>

        <div className="ms-auto flex min-w-0 shrink-0 items-center justify-end md:flex-1 gap-1 sm:gap-2">
          <div className="me-auto hidden min-w-0 md:block">
            <NavLinks
              locale={locale}
              labels={{ ariaMain: dict.nav.ariaMain, blog: dict.nav.blog, about: dict.nav.about }}
              menuLinks={menuLinks}
            />
          </div>
          <div className="hidden shrink-0 md:block md:w-40 lg:w-60">
            <SearchForm {...searchStrings} />
          </div>
          <LanguageSwitcher locale={locale} label={dict.header.language} />
          <AccentPicker locale={locale} />
          <ThemeToggle
            labels={{
              toggle: dict.themeToggle.toggle,
              toLight: dict.themeToggle.toLight,
              toDark: dict.themeToggle.toDark,
            }}
          />
          <MobileNav
            locale={locale}
            labels={{
              menu: dict.nav.menu,
              closeMenu: dict.nav.closeMenu,
              ariaMain: dict.nav.ariaMain,
              blog: dict.nav.blog,
              about: dict.nav.about,
            }}
            search={searchStrings}
            menuLinks={menuLinks}
          />
        </div>
      </div>
      <PreferenceError message={dict.header.preferencesError} retry={dict.error.tryAgain} />
    </header>
  );
}

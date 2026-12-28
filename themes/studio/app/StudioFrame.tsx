'use client';

import { usePageView } from '@mdhaps/forms/analytics';
import Link from 'next/link';
import { usePathname, useSearchParams } from 'next/navigation';
import { createContext, useContext, useEffect, type ReactNode } from 'react';

import type { PublicLanguages } from '../../default/lib/i18n/config';

import { AccentPicker } from './AccentPicker';
import type { settings } from './api';
import { defaultLocale, messages } from './i18n';
import { direction, localizedHref, routeLocale } from './routes';

const Primary = createContext(defaultLocale);

export function useRouteLocale() {
  const primary = useContext(Primary);
  return routeLocale(usePathname(), useSearchParams().get('lang')) ?? primary;
}

export function StudioFrame({
  site,
  languages,
  children,
}: {
  languages: PublicLanguages;
  site: Awaited<ReturnType<typeof settings>>;
  children: ReactNode;
}) {
  const locale = routeLocale(usePathname(), useSearchParams().get('lang'));
  const language = locale ?? languages.primary;
  const labels = messages[language];
  usePageView(usePathname(), language);

  // Next keeps this layout mounted during client-side navigation.
  useEffect(() => {
    document.documentElement.lang = language;
    document.documentElement.dir = direction(language);
  }, [language]);

  return (
    <>
      <a className="skip" href="#content">
        {labels.skip}
      </a>
      <header>
        <Link className="logo" href={localizedHref('/', locale)}>
          <svg aria-hidden="true" viewBox="0 0 44 40" width="44" height="40">
            <path
              fill="currentColor"
              d="M1 12 21 1v10L1 23zm0 14 20-12v10L1 36zm23-25 19 11v24L24 24z"
            />
            <path fill="var(--rust)" d="M12 33l10-6 10 6-10 6z" />
          </svg>
          {site.siteName}
        </Link>
        <nav aria-label={labels.navigation}>
          {site.menus.main
            ?.filter((link) => /^\/(?!\/)[^\\\s]*$/.test(link.url))
            .map(({ url, label }, i) => (
              <Link href={localizedHref(url, locale)} key={i}>
                {label === messages.ru.services
                  ? labels.services
                  : label === messages.ru.studio
                    ? labels.studio
                    : label}
              </Link>
            ))}
          <AccentPicker language={language} active={languages.active} />
        </nav>
      </header>
      <Primary.Provider value={languages.primary}>
        <main id="content">{children}</main>
      </Primary.Provider>
      <footer id="bureau">
        <span>{site.footerText === messages.ru.footer ? labels.footer : site.footerText}</span>
        <a href="#top">
          {labels.top} <span aria-hidden="true">↑</span>
        </a>
      </footer>
    </>
  );
}

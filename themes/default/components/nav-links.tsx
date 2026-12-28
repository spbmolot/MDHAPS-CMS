'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import type { Locale } from '@/lib/i18n/config';
import { useRouting } from '@/lib/i18n/client-routing';

export interface MenuLink {
  label: string;
  url: string;
}

interface NavLinksProps {
  locale: Locale;
  labels: {
    ariaMain: string;
    blog: string;
    about: string;
  };
  /** Custom menu items from the theme settings (menus.main). When present
   *  and non-empty they replace the default blog/about links. Labels are
   *  user content — the admin typed them, they are not localized. */
  menuLinks?: MenuLink[];
  /** horizontal — the desktop header row; vertical — the mobile menu panel */
  variant?: 'horizontal' | 'vertical';
  className?: string;
}

/**
 * Main navigation links with the active item highlighted and marked with
 * aria-current="page". A client component because the active state depends
 * on the current path; used both in the desktop header and in the mobile
 * menu panel. Links carry the locale prefix; the active state is matched
 * against the path with the locale prefix stripped off.
 */
export function NavLinks({
  locale,
  labels,
  menuLinks,
  variant = 'horizontal',
  className = '',
}: NavLinksProps) {
  const { localizedHref, stripLocalePrefix } = useRouting();
  const pathname = usePathname();
  const vertical = variant === 'vertical';

  // The browser path carries the locale prefix for non-default locales —
  // match active states against the clean path instead.
  const cleanPath = stripLocalePrefix(pathname || '/').path.replace(/\/+$/, '') || '/';

  // Custom menu items win when configured; the localized defaults otherwise.
  // Custom items keep their exact url — the admin may point them anywhere,
  // including outside the site — so no locale prefixing is applied.
  const links =
    menuLinks && menuLinks.length > 0
      ? menuLinks.map((item) => ({
          path: item.url,
          label: item.label,
          external: /^https?:\/\//.test(item.url),
          isActive: (path: string) => {
            const clean = item.url.replace(/\/+$/, '') || '/';
            return path === clean || (clean !== '/' && path.startsWith(`${clean}/`));
          },
        }))
      : [
          {
            path: '/blog',
            label: labels.blog,
            external: false,
            isActive: (path: string) => path === '/blog' || path.startsWith('/blog/'),
          },
          {
            path: '/about',
            label: labels.about,
            external: false,
            isActive: (path: string) => path === '/about',
          },
        ];

  return (
    <nav
      aria-label={labels.ariaMain}
      className={`${vertical ? 'flex flex-col gap-1' : 'flex max-w-full items-center gap-5 overflow-x-auto lg:gap-8'} ${className}`}
    >
      {links.map((link) => {
        const active = !link.external && link.isActive(cleanPath);
        return (
          <Link
            key={`${link.path}|${link.label}`}
            href={link.external ? link.path : localizedHref(locale, link.path)}
            aria-current={active ? 'page' : undefined}
            className={`relative whitespace-nowrap rounded-sm py-2 text-[15px] font-medium transition-colors hover:text-primary focus-visible:outline-offset-[-2px] ${active ? 'text-primary after:absolute after:inset-x-0 after:bottom-0 after:h-0.5 after:rounded-full after:bg-primary' : 'text-foreground'}`}
          >
            {link.label}
          </Link>
        );
      })}
    </nav>
  );
}

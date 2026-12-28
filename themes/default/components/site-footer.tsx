import { BrandMark } from './BrandMark';
import Link from 'next/link';
import type { Locale } from '@/lib/i18n/config';
import { getRouting } from '@/lib/i18n/routing';
import type { Dictionary } from '@/lib/i18n/dictionaries/en';
import type { ThemeSettings } from '@/lib/site-settings';
import { format } from '@/lib/i18n/format';

interface SiteFooterProps {
  locale: Locale;
  dict: Dictionary;
  settings?: ThemeSettings;
}

/**
 * Surface-level footer (no inversion): same surface as the rest of the page
 * chrome, separated by a border. Two columns — a short project description
 * and the navigation — stack on narrow screens; the copyright line sits
 * below them. Social links and the copyright line come from the theme
 * settings when the admin configured them.
 */
export async function SiteFooter({ locale, dict, settings }: SiteFooterProps) {
  const { localizedHref } = await getRouting();
  const socialLinks = settings?.socialLinks ?? [];
  const footerText = settings?.footerText;
  const siteName = settings?.siteName || 'MDHAPS';
  return (
    <footer className="mt-12 border-t border-border bg-surface-muted/60 sm:mt-20">
      <div className="shell py-10 sm:py-14">
        <div className="flex flex-wrap justify-between gap-10">
          <div>
            <div className="flex items-center gap-2.5">
              <BrandMark className="size-8" />
              <span className="text-lg font-extrabold tracking-[-0.04em]">{siteName}</span>
            </div>
            <p className="mt-4 max-w-md text-sm leading-relaxed text-muted">
              {dict.footer.description}
            </p>
          </div>

          <nav aria-label={dict.footer.ariaLabel}>
            <h2 className="text-sm font-semibold text-foreground">{dict.footer.navigate}</h2>
            <ul className="mt-4 flex flex-wrap gap-5">
              <li>
                <Link
                  href={localizedHref(locale, '/blog')}
                  className="rounded-sm text-sm text-muted transition-colors hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  {dict.footer.blog}
                </Link>
              </li>
              <li>
                <Link
                  href={localizedHref(locale, '/about')}
                  className="rounded-sm text-sm text-muted transition-colors hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  {dict.footer.about}
                </Link>
              </li>
              <li>
                <Link
                  href={localizedHref(locale, '/search')}
                  className="rounded-sm text-sm text-muted transition-colors hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  {dict.footer.search}
                </Link>
              </li>
            </ul>
          </nav>

          {socialLinks.length > 0 && (
            <nav aria-label={dict.footer.ariaSocial}>
              <h2 className="text-sm font-semibold text-foreground">{dict.footer.social}</h2>
              <ul className="mt-3 space-y-2">
                {socialLinks.map((link) => (
                  <li key={`${link.url}|${link.label}`}>
                    <a
                      href={link.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="rounded-sm text-sm text-muted transition-colors hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                    >
                      {link.label}
                    </a>
                  </li>
                ))}
              </ul>
            </nav>
          )}
        </div>

        <div className="mt-10 border-t border-border pt-6">
          <p className="text-sm text-muted">
            {footerText || format(dict.footer.copyright, { year: new Date().getFullYear() })}
          </p>
        </div>
      </div>
    </footer>
  );
}

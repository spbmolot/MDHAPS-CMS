import { globalCss, globalStyleProps, readStyles } from '../../../../packages/visual/global';
import type { Metadata } from 'next';
import '@fontsource-variable/inter';
import '../globals.css';
import { PageView } from './page-view';
import { SiteHeader } from '@/components/site-header';
import { SiteFooter } from '@/components/site-footer';
import { getDictionary } from '@/lib/i18n/get-dictionary';
import { getThemeSettings } from '@/lib/site-settings';
import { getRouting } from '@/lib/i18n/routing';
import { LanguageProvider } from '@/lib/i18n/client-routing';
import { isRtl, localeOg } from '@/lib/i18n/config';
import { localeOrDefault } from '@/lib/i18n/require-locale';

// The absolute base for canonical and hreflang URLs. In production set
// NEXT_PUBLIC_SITE_URL (e.g. https://example.com); the default is the dev server.
const siteUrl = (process.env.NEXT_PUBLIC_SITE_URL || 'http://localhost:3010').replace(/\/+$/, '');

// A plain string, not a template: pages that set their own metadata.title
// (a post's meta_title from the SEO plugin, 'Search', 'About', …) must be
// rendered verbatim in <title>, without any suffix.
export async function generateMetadata({
  params: route,
}: {
  params: Promise<{ locale: string }>;
}): Promise<Metadata> {
  const params = await route;
  const locale = localeOrDefault(params.locale);
  const dict = await getDictionary(locale);
  return {
    metadataBase: new URL(siteUrl),
    title: 'MDHAPS CMS',
    description: dict.site.metaDescription,
    openGraph: {
      locale: localeOg[locale],
    },
  };
}

// Anti-FOUC: a blocking inline script in <head>, before any content. Stored
// choice wins; with no stored choice the system preference applies.
const themeInitScript = `(function(){try{var t=localStorage.getItem('theme');var d=t==='dark'||(!t&&window.matchMedia('(prefers-color-scheme: dark)').matches);if(d){document.documentElement.classList.add('dark')}}catch(e){}})()`;

export default async function RootLayout({
  children,
  params: route,
}: {
  children: React.ReactNode;
  params: Promise<{ locale: string }>;
}) {
  const params = await route;
  // The middleware only lets valid prefixes through and rewrites everything
  // else to /en/…; the few paths that slip past the matcher (e.g. /test.txt)
  // are ended by the pages themselves with notFound(). The layout cannot do
  // that — a notFound() here would have no boundary above to catch it — so
  // it renders a fallback chrome for the brief moment the 404 takes over.
  const locale = localeOrDefault(params.locale);
  const [dict, settings, { languages }] = await Promise.all([
    getDictionary(locale),
    getThemeSettings(),
    getRouting(),
  ]);

  return (
    <html
      data-project-accent={readStyles(settings.globalStyles).accent}
      lang={locale}
      dir={isRtl(locale) ? 'rtl' : 'ltr'}
      suppressHydrationWarning
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeInitScript }} />
      </head>
      <body
        {...globalStyleProps(settings.globalStyles)}
        className="min-h-screen bg-background text-foreground"
      >
        {Object.keys(readStyles(settings.globalStyles)).length > 0 && <style>{globalCss}</style>}
        <a
          href="#main-content"
          className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-primary focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-primary-fg focus:shadow-pop"
        >
          {dict.skipLink}
        </a>
        <LanguageProvider value={languages}>
          <div className="flex min-h-screen flex-col">
            <SiteHeader locale={locale} dict={dict} settings={settings} />
            {/* tabIndex -1 lets the skip link move keyboard focus here;
              the container itself never appears in the tab order */}
            <main id="main-content" tabIndex={-1} className="min-w-0 flex-1 focus:outline-none">
              {children}
            </main>
            <SiteFooter locale={locale} dict={dict} settings={settings} />
          </div>
        </LanguageProvider>
        <PageView locale={locale} />
      </body>
    </html>
  );
}

// Do not bake the build machine's active languages into a different
// deployment. Generate the first response on demand, then use normal ISR.
export function generateStaticParams() {
  return [];
}

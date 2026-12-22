import type { Metadata } from 'next';
import '@fontsource-variable/inter';
import './globals.css';
import { I18nProvider } from '@/lib/i18n';
import { ThemeProvider } from '@/lib/theme';

export const metadata: Metadata = {
  title: 'MDHAPS Admin',
  description: 'Content Management System Admin Panel',
};

// Applies the stored theme before first paint so there is no flash of the
// wrong theme (FOUC). Must stay in sync with lib/theme.tsx.
const themeScript = `
(function () {
  try {
    var t = localStorage.getItem('theme');
    if (t === 'dark' || (t !== 'light' && window.matchMedia('(prefers-color-scheme: dark)').matches)) {
      document.documentElement.classList.add('dark');
    }
  } catch (e) {}
})();
`;

// Applies the stored interface locale's lang/dir before first paint, so RTL
// users never see an LTR flash. The rendered text itself starts in English
// and switches after mount (see lib/i18n). <html> has suppressHydrationWarning
// for the theme class already, so these attribute writes are safe.
// Must stay in sync with lib/i18n/index.tsx.
const localeScript = `
(function () {
  try {
    var l = localStorage.getItem('locale');
    if (l) {
      document.documentElement.lang = l;
      document.documentElement.dir = l === 'ar' ? 'rtl' : 'ltr';
    }
  } catch (e) {}
})();
`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
        <script dangerouslySetInnerHTML={{ __html: localeScript }} />
      </head>
      <body>
        <ThemeProvider>
          <I18nProvider>{children}</I18nProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}

import './globals.css';
import { language } from '../../lib/content';

/*ts:type LayoutProps = { children: React.ReactNode; params: Promise<{ path?: string[] }> };*/

export default async function Layout({ children, params } /*: LayoutProps */) {
  const locale = await language((await params).path);
  return (
    <html lang={locale} dir={locale === 'ar' ? 'rtl' : 'ltr'}>
      <body>{children}</body>
    </html>
  );
}

import manifest from '../../../theme.json';
import { locales } from '../../../lib/i18n/config';

// Return the capabilities bundled with this build, independent of CMS settings.
export const dynamic = 'force-dynamic';

export function GET() {
  return Response.json(
    {
      theme: 'default',
      version: manifest.version,
      pageBlocks: manifest.pageBlocks,
      reservedSlugs: manifest.reservedSlugs,
      locales,
    },
    { headers: { 'Cache-Control': 'no-store' } }
  );
}

import manifest from '../../../theme.json';

// Return the capabilities bundled with this build, independent of CMS settings.
export const dynamic = 'force-dynamic';

export function GET() {
  return Response.json(
    {
      theme: 'studio',
      version: manifest.version,
      pageBlocks: manifest.pageBlocks,
      reservedSlugs: manifest.reservedSlugs,
      locales: manifest.locales,
    },
    { headers: { 'Cache-Control': 'no-store' } }
  );
}

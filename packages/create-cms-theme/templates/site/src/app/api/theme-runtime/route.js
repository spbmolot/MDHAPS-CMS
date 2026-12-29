import manifest from '../../../../theme.json';

export const dynamic = 'force-dynamic';

export function GET() {
  return Response.json(
    {
      theme: manifest.name,
      version: manifest.version,
      pageBlocks: manifest.pageBlocks ?? [],
      reservedSlugs: manifest.reservedSlugs ?? [],
      locales: manifest.locales,
    },
    { headers: { 'Cache-Control': 'no-store' } }
  );
}

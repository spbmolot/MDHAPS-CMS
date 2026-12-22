import 'server-only';
import type { ImageMetadata } from '@mdhaps/sdk';
import { createServerConfig } from '@mdhaps/sdk/server';

export type MediaMap = Record<string, ImageMetadata>;

/** Resolve all local images for a page in batches, without fetching external images. */
export async function getImageMetadata(inputs: unknown[]): Promise<MediaMap> {
  const urls = [
    ...new Set(
      inputs.filter(
        (src): src is string =>
          typeof src === 'string' && src.startsWith('/uploads/') && src.length <= 500
      )
    ),
  ];
  if (!urls.length) return {};

  const { apiUrl } = createServerConfig();
  const queries: string[] = [];
  let query = '';
  let count = 0;
  for (const url of urls) {
    const part = new URLSearchParams({ url }).toString();
    if (query && (count >= 50 || query.length + part.length > 4000)) {
      queries.push(query);
      query = '';
      count = 0;
    }
    query += (query ? '&' : '') + part;
    count++;
  }
  if (query) queries.push(query);

  const results = await Promise.all(
    queries.map(async (params): Promise<MediaMap> => {
      try {
        const response = await fetch(`${apiUrl}/media/variants?${params}`, {
          next: { revalidate: 60, tags: ['media-variants'] },
          signal: AbortSignal.timeout(3000),
        });
        if (response.ok) return await response.json();
      } catch {
        // Originals remain usable while the API is offline or still on an older release.
      }
      return {};
    })
  );
  return Object.assign({}, ...results);
}

/** Let the browser select a WebP source. Keep tiny originals at their intrinsic density. */
export function imageSrcSet(metadata?: ImageMetadata) {
  const variants = metadata?.variants?.filter(
    (v) => v.mime_type === 'image/webp' && v.url.startsWith('/uploads/_variants/') && v.width > 0
  );
  if (!variants?.length) return undefined;
  return variants.length === 1
    ? variants[0].url
    : variants.map((v) => `${v.url} ${v.width}w`).join(', ');
}

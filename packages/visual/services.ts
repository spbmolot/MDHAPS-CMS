// Shared by Studio and the editor. The public API keeps a null slot for a
// missing service and never returns an unpublished draft.
export type ServiceCard = { slug: string; title: string; duration: string };
export type ServicePage = { items: (ServiceCard | null)[] };

export function serviceSlugs(slugs: unknown[]) {
  return [
    ...new Set(
      slugs.filter(
        (s): s is string =>
          typeof s === 'string' && s.length <= 255 && /^[a-z0-9]+(-+[a-z0-9]+)*$/.test(s)
      )
    ),
  ];
}

export async function readServiceCards(
  slugs: string[],
  locale: string,
  fetchPage: (body: { slugs: string[]; locale: string }) => Promise<ServicePage | null>
) {
  const unique = serviceSlugs(slugs);
  const cards = new Map<string, ServiceCard>();
  for (let i = 0; i < unique.length; i += 100) {
    const page = await fetchPage({ slugs: unique.slice(i, i + 100), locale });
    if (!page) throw new Error('Studio catalogue API is unavailable');
    for (const card of page.items) {
      if (card) cards.set(card.slug, card);
    }
  }
  return cards;
}

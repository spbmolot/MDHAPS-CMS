import type { LocaleCode } from '../../lib/i18n';
import type { FieldValues } from '../../lib/fieldValues';
import type { GlobalStyles } from '../../../../packages/visual/global';
import type { BlockDesign } from '../../../../packages/visual/design';
import type { PageTemplate } from './LibraryTemplates';
import { libraryLabels } from './LibraryLabels';
import { kitLabels } from './LibraryKitLabels';
import { siteCopy, type SiteId } from './LibrarySiteCopy';

export type KitPage = PageTemplate & { slug: string };
export type SiteKit = {
  id: SiteId;
  name: string;
  sector: string;
  styles: Required<GlobalStyles>;
  pages: KitPage[];
};

const specs = {
  sora: {
    name: 'Sora',
    paths: ['', '-classes', '-visit'],
    facts: [6, 6, 8],
    prices: [52, 138],
    styles: {
      background: '#FFFAF2',
      color: '#3B261F',
      accent: '#9D3925',
      font: 'sans',
      headingFont: 'serif',
      size: 18,
      headingSize: 58,
      gap: 54,
      radius: 26,
      maxWidth: 1160,
    },
  },
  loopline: {
    name: 'Loopline',
    paths: ['', '-sprints', '-handoff'],
    facts: [5, 6, 2],
    prices: [1800, 5400],
    styles: {
      background: '#101D2D',
      color: '#F0FAFF',
      accent: '#70E7EA',
      font: 'sans',
      headingFont: 'mono',
      size: 16,
      headingSize: 44,
      gap: 32,
      radius: 6,
      maxWidth: 1280,
    },
  },
  bruma: {
    name: 'Bruma',
    paths: ['', '-cabins', '-arrival'],
    facts: [2, 7, 18],
    prices: [120, 180],
    styles: {
      background: '#F0F2E8',
      color: '#23372C',
      accent: '#30593D',
      font: 'serif',
      headingFont: 'serif',
      size: 19,
      headingSize: 62,
      gap: 64,
      radius: 14,
      maxWidth: 1080,
    },
  },
} as const;

function panel(
  blocks: FieldValues[],
  tracks: number[],
  vertical: BlockDesign['vertical'] = 'start'
) {
  return {
    type: 'container',
    blocks,
    _design: {
      tracks,
      vertical,
      gap: 32,
      tablet: { tracks: [1], gap: 24 },
      mobile: { tracks: [1], gap: 16 },
    } satisfies BlockDesign,
  };
}

export const siteIds = Object.keys(specs) as SiteId[];

// The kit pages share only the common blocks of Default and Studio. They work
// without service IDs, private uploads, external assets or published neighbours.
export function siteKit(id: SiteId, language: LocaleCode): SiteKit {
  const spec = specs[id];
  const styles = spec.styles;
  const copy = siteCopy[language][id];
  const types = libraryLabels[language].catalog.types;
  const labels = kitLabels[language];
  const prices = new Intl.NumberFormat(language, {
    style: 'currency',
    currency: 'EUR',
    maximumFractionDigits: 0,
  });
  const cover: BlockDesign = {
    artwork: id === 'sora' ? 'pottery' : id === 'loopline' ? 'product' : 'cabin',
    color: styles.background,
    background: styles.accent,
    font: styles.headingFont,
    headingSize: styles.headingSize,
    padX: 48,
    padY: id === 'bruma' ? 88 : 60,
    radius: styles.radius,
    align: id === 'bruma' ? 'center' : 'start',
    tablet: { headingSize: 38, padX: 28, padY: 42 },
    mobile: { headingSize: 29, padX: 18, padY: 28, radius: Math.min(12, styles.radius) },
  };
  const grid: BlockDesign = {
    columns: 3,
    gap: 24,
    tablet: { columns: 1, gap: 18 },
    mobile: { gap: 12 },
  };
  const quote = ([title, text]: [string, string]) => ({
    type: 'quote',
    title,
    text,
    _design: {
      font: styles.headingFont,
      background: styles.background,
      color: styles.color,
      radius: styles.radius,
      padX: 28,
      padY: 36,
      tablet: { padY: 24 },
      mobile: { padX: 16, padY: 18 },
    } satisfies BlockDesign,
  });
  const items = (entries: [string, string][]) => entries.map(([title, text]) => ({ title, text }));
  const overview = { type: 'faq', title: labels.overview, items: items(copy.pages.slice(1)) };
  const stats = {
    type: 'stats',
    title: labels.facts,
    items: copy.facts.map((text, i) => ({ title: spec.facts[i].toLocaleString(language), text })),
    _design: grid,
  };
  const steps = { type: 'steps', title: types.steps, items: items(copy.steps), _design: grid };
  const pricing = {
    type: 'pricing',
    title: types.pricing,
    items: copy.offers.map(([title, text], i) => ({
      title,
      text,
      price: prices.format(spec.prices[i]),
    })),
    _design: { ...grid, columns: 2 },
  };
  const faq = { type: 'faq', title: types.faq, items: items(copy.questions) };
  const note = quote(copy.note);
  const tip = quote(copy.tip);
  const compositions: Record<SiteId, FieldValues[][]> = {
    sora: [
      [stats, panel([note, overview], [7, 5], 'center')],
      [steps, pricing],
      [faq, tip],
    ],
    loopline: [
      [panel([overview, note], [4, 5]), stats],
      [pricing, steps],
      [tip, faq],
    ],
    bruma: [
      [note, panel([overview, { ...stats, _design: { ...grid, columns: 1 } }], [5, 3], 'center')],
      [pricing, faq],
      [steps, tip],
    ],
  };
  const pages = copy.pages.map(([title, text], index) => {
    const hero = {
      type: 'hero',
      title,
      text,
      _design:
        index === 0
          ? cover
          : { ...cover, background: styles.background, color: styles.color, padY: 36 },
    };
    return {
      slug: id + spec.paths[index],
      name: spec.name + ' · ' + title,
      blocks: [hero, ...compositions[id][index]],
    };
  });
  return { id, name: spec.name, sector: copy.sector, styles: { ...styles }, pages };
}

export function validKitAddresses(slugs: string[]) {
  return (
    slugs.length === 3 &&
    new Set(slugs).size === slugs.length &&
    slugs.every((slug) => slug.length <= 120 && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(slug))
  );
}

export function draftPayload(kit: SiteKit, slugs: string[]) {
  if (!validKitAddresses(slugs)) throw Error('Invalid site addresses');
  return {
    pages: kit.pages.map(({ name, blocks }, index) => ({
      slug: slugs[index],
      fields: { title: name, blocks: structuredClone(blocks) },
    })),
  };
}

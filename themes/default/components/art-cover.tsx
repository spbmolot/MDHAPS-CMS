import type { ReactNode } from 'react';

import { chromeProps, isBlockDesign, layers, resolveDesign } from '../../../packages/visual/design';
import { CabinArt } from './art-cabin';
import { PotteryArt } from './art-pottery';
import { ProductArt } from './art-product';

const collection = { pottery: PotteryArt, product: ProductArt, cabin: CabinArt };

/** A single illustration for all matching breakpoints. Existing covers keep the theme's own markup. */
export function CoverArt({ design, children }: { design: unknown; children: ReactNode }) {
  if (!isBlockDesign(design)) return children;
  const choices = layers.map((device) => resolveDesign(design, device).artwork ?? 'theme');
  if (choices.every((kind) => kind === 'theme')) return children;
  return [...new Set(choices)].map((kind) => {
    const visible = layers.filter((_, i) => choices[i] === kind);
    const Art = kind === 'theme' ? undefined : collection[kind];
    return (
      <div
        data-artwork={kind}
        key={kind}
        {...chromeProps(visible)}
        style={{ minWidth: 0, width: '100%', alignSelf: 'center' }}
      >
        {Art ? <Art /> : children}
      </div>
    );
  });
}

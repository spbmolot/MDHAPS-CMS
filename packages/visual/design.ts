/** Shared by the editor and both themes. CMS data never supplies CSS property names. */
export type BlockDesign = {
  padY?: number;
  padX?: number;
  background?: string;
  backgroundImage?: string;
  color?: string;
  font?: 'sans' | 'serif' | 'mono';
  size?: number;
  headingSize?: number;
  align?: 'start' | 'center' | 'end';
  weight?: 400 | 500 | 600 | 700 | 800;
};

const families = {
  sans: 'system-ui, sans-serif',
  serif: 'Georgia, "Times New Roman", serif',
  mono: 'ui-monospace, Consolas, monospace',
};

export function isDesignImage(value: unknown): value is string {
  return (
    typeof value === 'string' &&
    value.length <= 500 &&
    /^\/uploads\/(?:[\p{L}\p{N}_-][\p{L}\p{N} _-]*\/)*[\p{L}\p{N}_-][\p{L}\p{N} _.-]*\.(?:jpe?g|png|webp|gif|svg|avif)$/u.test(
      value
    )
  );
}

const px = (min: number, max: number) => (value: unknown) =>
  typeof value === 'number' && Number.isInteger(value) && value >= min && value <= max;
const hex = (value: unknown) => typeof value === 'string' && /^#[0-9a-fA-F]{6}$/.test(value);

// Keep the limits in sync with BlockDesign in app/services/content_types.py.
const validators: Record<keyof BlockDesign, (value: unknown) => boolean> = {
  padY: px(0, 160),
  padX: px(0, 120),
  background: hex,
  backgroundImage: isDesignImage,
  color: hex,
  font: (value) => typeof value === 'string' && Object.hasOwn(families, value),
  size: px(12, 36),
  headingSize: px(18, 96),
  align: (value) => value === 'start' || value === 'center' || value === 'end',
  weight: (value) => typeof value === 'number' && [400, 500, 600, 700, 800].includes(value),
};

export function isBlockDesign(value: unknown): value is BlockDesign {
  if (!value || typeof value !== 'object') return false;
  const prototype = Object.getPrototypeOf(value);
  if (prototype !== Object.prototype && prototype !== null) return false;
  return Object.entries(value).every(
    ([key, v]) => Object.hasOwn(validators, key) && validators[key as keyof BlockDesign](v)
  );
}

function mediaOrigin(uploadBase: string) {
  if (!uploadBase) return '';
  try {
    const url = new URL(uploadBase);
    if (url.protocol === 'https:' || url.protocol === 'http:') return url.origin;
  } catch {
    // A relative API URL is served by the site's own reverse proxy.
  }
  return '';
}

function styles(design: BlockDesign, uploadBase: string) {
  return {
    paddingBlock: design.padY === undefined ? undefined : design.padY + 'px',
    paddingInline: design.padX === undefined ? undefined : design.padX + 'px',
    backgroundColor: design.background,
    ...(design.backgroundImage && {
      backgroundImage: 'url("' + mediaOrigin(uploadBase) + design.backgroundImage + '")',
      backgroundPosition: 'center',
      backgroundSize: 'cover',
    }),
    color: design.color,
    textAlign: design.align,
    fontFamily: design.font && families[design.font],
    fontSize: design.size && design.size + 'px',
    fontWeight: design.weight,
    '--visual-heading': design.headingSize && design.headingSize + 'px',
    '--visual-align': design.align,
  };
}

export function designStyle(value: unknown, uploadBase = '') {
  return isBlockDesign(value) ? styles(value, uploadBase) : {};
}

/** Apply the same descendant overrides in the canvas and on the published page. */
export function designProps(value: unknown, uploadBase = '') {
  return isBlockDesign(value)
    ? { style: styles(value, uploadBase), 'data-visual-block': Object.keys(value).join(' ') }
    : {};
}

const text = ':is(h1,h2,h3,h4,h5,h6,p,small,figcaption,.duration,.prose,.card)';
// Flat tokens keep the default styles of every property the author did not touch.
export const designCss = [
  '[data-visual-block~="color"] ' + text + '{color:inherit}',
  '[data-visual-block~="weight"] ' + text + '{font-weight:inherit}',
  '[data-visual-block~="font"] ' + text + '{font-family:inherit}',
  '[data-visual-block~="size"] :is(p,small,figcaption,.duration,.prose,.card){font-size:inherit;line-height:1.5}',
  '[data-visual-block~="headingSize"] :is(h1,h2,h3,h4,h5,h6){font-size:var(--visual-heading);line-height:1.18}',
  '[data-visual-block~="align"] ' + text + '{text-align:var(--visual-align)}',
  '[data-visual-block~="align"] :is(small,.eyebrow,h2){justify-content:var(--visual-align)}',
  '[data-visual-block~="align"] h2::after{display:none}',
].join('');

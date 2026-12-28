/** Shared by the editor and both themes. CMS data never supplies CSS property names. */
export interface DesignSettings {
  padX?: number;
  padY?: number;
  gap?: number;
  radius?: number;
  columns?: 1 | 2 | 3 | 4;
  tracks?: number[];
  artwork?: 'theme' | 'pottery' | 'product' | 'cabin';
  span?: number;
  vertical?: 'start' | 'center' | 'end' | 'stretch';
  hidden?: boolean;
  background?: string;
  backgroundImage?: string | null;
  color?: string;
  font?: 'sans' | 'serif' | 'mono';
  size?: number;
  headingSize?: number;
  align?: 'start' | 'center' | 'end';
  weight?: 400 | 500 | 600 | 700 | 800;
}

export interface BlockDesign extends DesignSettings {
  tablet?: DesignSettings;
  mobile?: DesignSettings;
}

export type Viewport = 'desktop' | 'tablet' | 'mobile';
export const widths = { desktop: 1280, tablet: 768, mobile: 390 } as const;
type Key = keyof DesignSettings;

export const families = {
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
const validators: Record<Key, (value: unknown) => boolean> = {
  padY: px(0, 160),
  padX: px(0, 120),
  gap: px(0, 96),
  radius: px(0, 80),
  columns: px(1, 4),
  tracks: (v) =>
    Array.isArray(v) && v.length >= 1 && v.length <= 4 && Array.from(v).every(px(1, 12)),
  span: px(1, 4),
  artwork: (v) => v === 'theme' || v === 'pottery' || v === 'product' || v === 'cabin',
  vertical: (v) => v === 'start' || v === 'center' || v === 'end' || v === 'stretch',
  hidden: (value) => typeof value === 'boolean',
  background: hex,
  backgroundImage: (value) => value === null || isDesignImage(value),
  color: hex,
  font: (value) => typeof value === 'string' && Object.hasOwn(families, value),
  size: px(12, 36),
  headingSize: px(18, 96),
  align: (value) => value === 'start' || value === 'center' || value === 'end',
  weight: (value) => typeof value === 'number' && [400, 500, 600, 700, 800].includes(value),
};

function validLayer(value: unknown, base = false): boolean {
  if (!value || typeof value !== 'object') return false;
  const prototype = Object.getPrototypeOf(value);
  if (prototype !== Object.prototype && prototype !== null) return false;
  return Object.entries(value).every(([key, v]) =>
    base && (key === 'tablet' || key === 'mobile')
      ? validLayer(v)
      : Object.hasOwn(validators, key) && validators[key as Key](v)
  );
}

export function isBlockDesign(value: unknown): value is BlockDesign {
  return validLayer(value, true);
}

export function designLayer(
  { tablet, mobile, ...base }: BlockDesign,
  device: Viewport
): DesignSettings {
  if (device === 'desktop') return base;
  return (device === 'tablet' ? tablet : mobile) ?? {};
}

export function resolveDesign(
  { tablet, mobile, ...base }: BlockDesign,
  device: Viewport
): DesignSettings {
  if (device === 'desktop') return base;
  return device === 'tablet' ? { ...base, ...tablet } : { ...base, ...tablet, ...mobile };
}

// Removing the last override must restore the exact original document, without empty layers.
export function replaceLayer(
  design: BlockDesign,
  device: Viewport,
  layer: DesignSettings
): BlockDesign {
  if (device === 'desktop') {
    return {
      ...layer,
      ...(design.tablet && { tablet: design.tablet }),
      ...(design.mobile && { mobile: design.mobile }),
    };
  }
  const next = { ...design };
  if (Object.keys(layer).length) next[device] = layer;
  else delete next[device];
  return next;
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

export const layers = ['desktop', 'tablet', 'mobile'] as const;

export function hiddenOn(value: unknown): Viewport[] {
  if (!isBlockDesign(value)) return [];
  const tablet = value.tablet?.hidden ?? value.hidden;
  const visibility = { desktop: value.hidden, tablet, mobile: value.mobile?.hidden ?? tablet };
  return layers.filter((device) => visibility[device]);
}

/** Visibility of the heading, navigation and actions associated with responsive sections. */
export function chromeProps(visible: readonly Viewport[]) {
  if (!visible.length) return { hidden: true, style: { display: 'none' } };
  if (layers.every((device) => visible.includes(device))) return {};
  return { 'data-visual-only': visible.join(' ') };
}

function cssValue(key: Key, value: Exclude<DesignSettings[Key], undefined>, uploadBase: string) {
  if (key === 'backgroundImage')
    return value === null ? 'none' : 'url("' + mediaOrigin(uploadBase) + value + '")';
  if (key === 'font') return families[value as keyof typeof families];
  if (typeof value === 'number' && key !== 'weight' && key !== 'columns') return value + 'px';
  return String(value);
}

function variables(design: BlockDesign, uploadBase: string) {
  const style: { [key: `--${string}`]: string; color?: string } = {};
  for (const device of layers) {
    const layer = designLayer(design, device);
    for (const key of Object.keys(layer) as Key[]) {
      const value = layer[key];
      if (!['tracks', 'span', 'vertical', 'hidden', 'artwork'].includes(key) && value !== undefined)
        style[`--v-${device}-${key}`] = cssValue(key, value, uploadBase);
    }
  }
  return style;
}

/** Inline styles for existing external callers without the shared theme stylesheet. */
export function designStyle(value: unknown, uploadBase = '', device: Viewport = 'desktop') {
  if (!isBlockDesign(value)) return {};
  const design = resolveDesign(value, device);
  return {
    paddingBlock: design.padY === undefined ? undefined : design.padY + 'px',
    paddingInline: design.padX === undefined ? undefined : design.padX + 'px',
    backgroundColor: design.background,
    ...(design.backgroundImage !== undefined && {
      backgroundImage: cssValue('backgroundImage', design.backgroundImage, uploadBase),
      backgroundPosition: 'center',
      backgroundSize: 'cover',
    }),
    ...(design.hidden && { display: 'none' }),
    ...(design.radius !== undefined && { borderRadius: design.radius + 'px' }),
    color: design.color,
    textAlign: design.align,
    fontFamily: design.font && families[design.font],
    fontSize: design.size && design.size + 'px',
    fontWeight: design.weight,
    '--visual-heading': design.headingSize && design.headingSize + 'px',
    '--visual-align': design.align,
  };
}

export function designProps(value: unknown, uploadBase = '') {
  if (!isBlockDesign(value)) return {};
  const hidden = hiddenOn(value);
  return {
    style: variables(value, uploadBase),
    'data-visual-block': Object.keys(designLayer(value, 'desktop')).join(' '),
    'data-visual-tablet': value.tablet && Object.keys(value.tablet).join(' '),
    'data-visual-mobile': value.mobile && Object.keys(value.mobile).join(' '),
    'data-visual-hide': hidden.length ? hidden.join(' ') : undefined,
  };
}

export function layoutProps(value: unknown, uploadBase = '') {
  const safe = isBlockDesign(value) ? value : {};
  const props = designProps(safe, uploadBase);
  const style = { ...props.style };
  for (const device of layers) {
    const layer = resolveDesign(safe, device);
    const tracks = layer.tracks ?? [1];
    style[`--layout-${device}-tracks`] = tracks.map((n) => `minmax(0,${n}fr)`).join(' ');
    style[`--layout-${device}-count`] = String(tracks.length);
    style[`--layout-${device}-vertical`] = layer.vertical ?? 'stretch';
    style[`--layout-${device}-gap`] =
      layer.gap === undefined ? 'var(--project-gap,24px)' : layer.gap + 'px';
  }
  return { ...props, style };
}

export function cellProps(value: unknown, editing = false) {
  const safe = isBlockDesign(value) ? value : {};
  const style: { [key: `--${string}`]: string; color?: string } = {};
  for (const device of layers) {
    style[`--cell-${device}-span`] = String(resolveDesign(safe, device).span ?? 1);
  }
  const hidden = editing ? [] : hiddenOn(safe);
  return { style, 'data-visual-hide': hidden.length ? hidden.join(' ') : undefined };
}

function gridRules(device: Viewport) {
  return `[data-visual-layout]{grid-template-columns:var(--layout-${device}-tracks);align-items:var(--layout-${device}-vertical);gap:min(var(--layout-${device}-gap),16cqi)}
    [data-visual-cell]{grid-column:span min(var(--cell-${device}-span),var(--layout-${device}-count))}`;
}

// Only emit rules for properties with a corresponding token. Theme defaults for
// the other properties must survive, even if the first override is on a phone.
const text =
  ':is(h1,h2,h3,h4,h5,h6,dd,p,dt,small,figcaption,.duration,.prose,.card,[data-visual-text])';
function rules(device: Viewport) {
  const attr = device === 'desktop' ? 'block' : device;
  const selector = (key: Key) =>
    `:is(section,div,article)[data-visual-block][data-visual-${attr}~="${key}"]`;
  const v = (key: Key) => `var(--v-${device}-${key})`;
  return [
    `${selector('padY')}{padding-block:${v('padY')}}`,
    `${selector('padX')}{padding-inline:${v('padX')}}`,
    `${selector('radius')}{border-radius:${v('radius')}}`,
    // Three large gaps must never consume all available space on a narrow screen.
    `${selector('gap')}{container-type:inline-size}`,
    `${selector('gap')}:where(:not([data-block='container'])) [data-visual-grid]{gap:min(${v('gap')},16cqi)}`,
    `${selector('columns')}:where(:not([data-block='container'])) [data-visual-grid]{grid-template-columns:repeat(${v('columns')},minmax(0,1fr))}`,
    `${selector('background')}{background-color:${v('background')}}`,
    `${selector('backgroundImage')}{background-image:${v('backgroundImage')};background-position:center;background-size:cover}`,
    `${selector('color')}{color:${v('color')}}`,
    `${selector('color')}:where(:not([data-block="container"])) ${text}{color:${v('color')}}`,
    `${selector('weight')},${selector('weight')}:where(:not([data-block="container"])) ${text}{font-weight:${v('weight')}}`,
    `${selector('font')},${selector('font')}:where(:not([data-block="container"])) ${text}{font-family:${v('font')}}`,
    `${selector('size')}{font-size:${v('size')}}`,
    `${selector('size')}:where(:not([data-block="container"])) :is(p,dt,small,figcaption,.duration,.prose,.card,[data-visual-text]){font-size:${v('size')};line-height:1.5}`,
    `${selector('headingSize')}:where(:not([data-block="container"])) :is(h1,h2,h3,h4,h5,h6,dd){font-size:${v('headingSize')};line-height:1.18}`,
    `${selector('align')},${selector('align')}:where(:not([data-block="container"])) ${text}{text-align:${v('align')}}`,
    `${selector('align')}:where(:not([data-block="container"])) :is(small,.eyebrow,h2){justify-content:${v('align')}}`,
    `${selector('align')}:where(:not([data-block="container"])) h2::after{display:none}`,
  ].join('');
}

// A zoomed editor must follow the canvas width, not the outer browser window.
function stylesheet(query: '@media' | '@container pageCanvas') {
  const hide = (device: Viewport) =>
    `[data-visual-only]:not([data-visual-only~="${device}"]),:is([data-visual-block],[data-visual-cell])[data-visual-hide~="${device}"]{display:none!important}`;
  return [
    '[data-block="container"]{container-type:inline-size;min-width:0}[data-visual-layout]{display:grid;min-width:0;overflow-wrap:anywhere}[data-visual-cell]{container:visualCell / inline-size;min-width:0;display:grid;grid-template-columns:minmax(0,1fr)}[data-visual-cell] [data-block]{min-width:0;max-width:100%;width:100%;box-sizing:border-box}',
    // Inside a narrow column card grids use the available space, even on desktop.
    // Deliberate per-section column counts still override this default.
    '@container visualCell (width < 560px){[data-visual-cell] [data-visual-grid]{grid-template-columns:minmax(0,1fr)}[data-visual-cell] :where([data-block="cta"]){padding:min(24px,6cqi)}[data-visual-cell] [data-block="cta"] :is(.button,a,button){max-width:100%;white-space:normal;overflow-wrap:anywhere}}',
    gridRules('desktop'),
    rules('desktop'),
    `${query} (width >= 1024px){${hide('desktop')}}`,
    `${query} (width < 1024px){${gridRules('tablet')}${rules('tablet')}}`,
    `${query} (640px <= width < 1024px){${hide('tablet')}}`,
    `${query} (width < 640px){${gridRules('mobile')}${rules('mobile')}${hide('mobile')}}`,
    // A deeply nested grid can be much narrower than the active viewport.
    '@container (width < 240px){[data-visual-layout]{grid-template-columns:minmax(0,1fr);--layout-desktop-count:1;--layout-tablet-count:1;--layout-mobile-count:1}}',
  ].join('');
}
export const designCss = stylesheet('@media');
export const canvasDesignCss = stylesheet('@container pageCanvas');

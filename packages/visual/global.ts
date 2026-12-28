import { families } from './design';

export interface GlobalStyles {
  background?: string;
  color?: string;
  accent?: string;
  font?: keyof typeof families;
  headingFont?: keyof typeof families;
  size?: number;
  headingSize?: number;
  radius?: number;
  gap?: number;
  maxWidth?: number;
}
export const dimensions = {
  size: [12, 24],
  headingSize: [24, 96],
  radius: [0, 48],
  gap: [0, 96],
  maxWidth: [760, 1680],
} as const;
const palette = ['background', 'color', 'accent'] as const;

export function readStyles(input: unknown): GlobalStyles {
  const result: GlobalStyles = {};
  if (!input || typeof input !== 'object' || Array.isArray(input)) return result;
  const data = input as Record<string, unknown>;
  for (const key of palette) {
    const v = data[key];
    if (typeof v === 'string' && /^#[0-9a-f]{6}$/i.test(v)) result[key] = v;
  }
  for (const key of ['headingFont', 'font'] as const) {
    const v = data[key];
    if (v === 'sans' || v === 'serif' || v === 'mono') result[key] = v;
  }
  for (const key of Object.keys(dimensions) as (keyof typeof dimensions)[]) {
    const [min, max] = dimensions[key];
    const v = data[key];
    if (typeof v === 'number' && Number.isInteger(v) && v >= min && v <= max) result[key] = v;
  }
  return result;
}

export function globalStyleProps(input: unknown, preview = false) {
  const styles = readStyles(input);
  const keys = Object.keys(styles) as (keyof GlobalStyles)[];
  if (!keys.length) return {};
  const style: { [key: `--${string}`]: string; color?: string } = {};
  for (const key of keys) {
    const value = styles[key]!;
    style[`--project-${key}`] =
      typeof value === 'number'
        ? value + 'px'
        : key === 'font' || key === 'headingFont'
          ? families[value as keyof typeof families]
          : value;
    if (key === 'color' || key === 'background' || key === 'accent') {
      const rgb = String(value)
        .slice(1)
        .match(/../g)!
        .map((n) => parseInt(n, 16));
      style[`--project-${key}-rgb`] = rgb.join(' ');
    }
  }
  if (styles.color && styles.background) {
    const base = style['--project-background-rgb'].split(' ').map(Number);
    const ink = style['--project-color-rgb'].split(' ').map(Number);
    const mix = (weight: number) =>
      ink.map((n, i) => Math.round(n * weight + base[i] * (1 - weight))).join(' ');
    style['--project-muted'] = mix(0.76);
    style['--project-panel'] = mix(0.055);
    style['--project-line'] = mix(0.22);
    style['--project-strong'] = mix(0.38);
    style['--project-dark'] = String(base[0] * 0.299 + base[1] * 0.587 + base[2] * 0.114 < 128);
  }
  return {
    style,
    'data-visual-global': keys.join(' '),
    'data-project-preview': preview || undefined,
    'data-project-dark': style['--project-dark'] === 'true' || undefined,
  };
}

// Project defaults have lower specificity than any explicit responsive block rule.
// Keep the visitor's dark palette and personal accent. Preview the authored palette in the editor.
const root = '[data-visual-global';
const paletteRules = (prefix: string) => `
${prefix}[data-visual-global~="background"]{--paper:var(--project-background);--bg-rgb:var(--project-background-rgb);background-color:var(--project-background)}
${prefix}[data-visual-global~="color"][data-visual-global~="background"]{
   --surface-rgb:var(--project-background-rgb);--surface-muted-rgb:var(--project-panel);
   --fg-muted-rgb:var(--project-muted);--border-rgb:var(--project-line);--border-strong-rgb:var(--project-strong);
   --quiet:rgb(var(--project-muted));--line:rgb(var(--project-line));--rule:var(--line);
   --muted:var(--quiet);--wash:rgb(var(--project-panel))
}
${prefix}[data-project-dark]{--primary-rgb:var(--brand-dark-rgb);--primary-hover-rgb:var(--brand-dark-hover-rgb);--primary-fg-rgb:var(--project-background-rgb);--rust:rgb(var(--brand-dark-rgb))}
${prefix}[data-visual-global~="color"]{--ink:var(--project-color);--fg-rgb:var(--project-color-rgb);color:var(--project-color)}
`;
export const globalCss = [
  paletteRules(':where(html:not(.dark)) body'),
  paletteRules('[data-project-preview]'),
  `
[data-project-preview][data-visual-global~="accent"]{--brand:var(--project-accent);--primary:var(--project-accent);--primary-rgb:var(--project-accent-rgb)}
${root}~="font"]{font-family:var(--project-font)}
${root}~="headingFont"] :is(h1,h2,h3,h4,h5,h6,dd){font-family:var(--project-headingFont)}
${root}~="size"],${root}~="size"] :is(p,dt,figcaption,.prose,[data-visual-text]){font-size:var(--project-size);line-height:1.5}
${root}~="headingSize"] :is(h1,h2,dd){font-size:var(--project-headingSize);line-height:1.15}
${root}~="radius"] :is([data-block],.button,.action),${root}~="radius"] :where([data-block] img,[data-visual-grid]>li){border-radius:var(--project-radius)}
${root}~="gap"] [data-visual-grid]{gap:min(var(--project-gap),16cqi)}
${root}~="maxWidth"] :is(.shell,[data-visual-shell]),body#top[data-visual-global~="maxWidth"]{max-width:var(--project-maxWidth)}
`,
].join('');

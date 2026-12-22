import type { Config } from 'tailwindcss';

/**
 * Design tokens are CSS variables (see app/globals.css) referenced through
 * rgb()/var() here, so every utility class stays in sync with the active theme.
 * The `*-rgb` variables hold space-separated RGB triplets, which makes
 * opacity modifiers (`bg-primary/10`, `text-success/80`) work everywhere.
 */
const triplet = (name: string) => `rgb(var(--${name}-rgb) / <alpha-value>)`;

const config: Config = {
  darkMode: 'class',
  content: [
    './pages/**/*.{js,ts,jsx,tsx,mdx}',
    './components/**/*.{js,ts,jsx,tsx,mdx}',
    './app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        background: triplet('bg'),
        surface: {
          DEFAULT: triplet('surface'),
          muted: triplet('surface-muted'),
        },
        foreground: triplet('fg'),
        muted: triplet('fg-muted'),
        border: triplet('border'),
        'border-strong': triplet('border-strong'),
        primary: {
          DEFAULT: triplet('primary'),
          hover: triplet('primary-hover'),
          foreground: triplet('primary-fg'),
        },
        accent: triplet('accent'),
        success: triplet('success'),
        warning: triplet('warning'),
        danger: triplet('danger'),
        // --ring already carries its alpha channel, so it is referenced as-is
        ring: 'var(--ring)',
      },
      backgroundImage: {
        'brand-gradient': 'linear-gradient(135deg, var(--primary) 0%, var(--accent) 100%)',
      },
      boxShadow: {
        card: 'var(--shadow-card)',
        pop: 'var(--shadow-pop)',
      },
    },
  },
  plugins: [],
};
export default config;

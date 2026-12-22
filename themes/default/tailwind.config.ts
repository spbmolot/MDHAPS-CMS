import type { Config } from 'tailwindcss';

// Colors are built from the RGB triplets in globals.css so that every token
// also supports opacity variants (bg-primary/10, border-danger/30, …).
const withAlpha = (variable: string) => `rgb(var(${variable}) / <alpha-value>)`;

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
        background: withAlpha('--bg-rgb'),
        surface: withAlpha('--surface-rgb'),
        'surface-muted': withAlpha('--surface-muted-rgb'),
        border: withAlpha('--border-rgb'),
        'border-strong': withAlpha('--border-strong-rgb'),
        foreground: withAlpha('--fg-rgb'),
        muted: withAlpha('--fg-muted-rgb'),
        primary: withAlpha('--primary-rgb'),
        'primary-hover': withAlpha('--primary-hover-rgb'),
        'primary-fg': withAlpha('--primary-fg-rgb'),
        accent: withAlpha('--accent-rgb'),
        success: withAlpha('--success-rgb'),
        warning: withAlpha('--warning-rgb'),
        danger: withAlpha('--danger-rgb'),
        ring: 'var(--ring)',
      },
      // A bare `border`/`divide-*`/`ring` without a color uses the border token
      borderColor: {
        DEFAULT: withAlpha('--border-rgb'),
      },
      boxShadow: {
        card: 'var(--shadow-card)',
        'card-hover': 'var(--shadow-card-hover)',
        pop: 'var(--shadow-pop)',
      },
      typography: {
        DEFAULT: {
          css: {
            maxWidth: 'none',
          },
        },
      },
    },
  },
  plugins: [require('@tailwindcss/typography')],
};
export default config;

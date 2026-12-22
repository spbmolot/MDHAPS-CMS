/**
 * Default Theme Manifest
 *
 * Полноценная демо-тема с токенами и слотами
 */

import type { ThemeManifest } from './types'

export const defaultManifest: ThemeManifest = {
  meta: {
    name: 'MDHAPS Default Theme',
    version: '1.0.0',
    description: 'Современная темная тема для MDHAPS CMS',
    author: 'MDHAPS Team',
    license: 'MIT',
    homepage: 'https://github.com/spbmolot/MDHAPS-CMS',
    tags: ['dark', 'modern', 'professional'],
    mdhapsVersion: '1.0.0',
  },

  tokens: {
    colors: {
      brand: {
        primary: '#6C5CE7',
        secondary: '#00CEC9',
        accent: '#A29BFE',
      },
      background: {
        default: '#1a1a2e',
        surface: '#2d2d44',
        elevated: '#3e3e5e',
        overlay: 'rgba(0, 0, 0, 0.8)',
      },
      text: {
        primary: '#FFFFFF',
        secondary: 'rgba(255, 255, 255, 0.9)',
        muted: 'rgba(255, 255, 255, 0.7)',
        disabled: 'rgba(255, 255, 255, 0.4)',
        inverse: '#1a1a2e',
      },
      border: {
        default: 'rgba(255, 255, 255, 0.1)',
        muted: 'rgba(255, 255, 255, 0.05)',
        focus: '#6C5CE7',
      },
      semantic: {
        success: '#2ECC71',
        error: '#E74C3C',
        warning: '#F1C40F',
        info: '#3498DB',
      },
    },

    typography: {
      fontFamily: {
        sans: 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
        mono: '"Fira Code", "Courier New", monospace',
        heading: 'Inter, sans-serif',
      },
      fontSize: {
        xs: '0.75rem',
        sm: '0.875rem',
        base: '1rem',
        lg: '1.125rem',
        xl: '1.25rem',
        '2xl': '1.5rem',
        '3xl': '1.875rem',
        '4xl': '2.25rem',
        '5xl': '3rem',
        '6xl': '3.75rem',
      },
      fontWeight: {
        light: 300,
        normal: 400,
        medium: 500,
        semibold: 600,
        bold: 700,
      },
      lineHeight: {
        tight: 1.2,
        normal: 1.5,
        relaxed: 1.75,
        loose: 2,
      },
      letterSpacing: {
        tight: '-0.025em',
        normal: '0',
        wide: '0.025em',
      },
    },

    spacing: {
      0: '0',
      1: '0.25rem',
      2: '0.5rem',
      3: '0.75rem',
      4: '1rem',
      5: '1.25rem',
      6: '1.5rem',
      8: '2rem',
      10: '2.5rem',
      12: '3rem',
      16: '4rem',
      20: '5rem',
      24: '6rem',
      32: '8rem',
      40: '10rem',
      48: '12rem',
      56: '14rem',
      64: '16rem',
    },

    borderRadius: {
      none: '0',
      sm: '0.25rem',
      base: '0.375rem',
      md: '0.5rem',
      lg: '0.75rem',
      xl: '1rem',
      '2xl': '1.5rem',
      '3xl': '2rem',
      full: '9999px',
    },

    shadows: {
      none: 'none',
      sm: '0 1px 2px 0 rgba(0, 0, 0, 0.05)',
      base: '0 1px 3px 0 rgba(0, 0, 0, 0.1), 0 1px 2px 0 rgba(0, 0, 0, 0.06)',
      md: '0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06)',
      lg: '0 10px 15px -3px rgba(0, 0, 0, 0.1), 0 4px 6px -2px rgba(0, 0, 0, 0.05)',
      xl: '0 20px 25px -5px rgba(0, 0, 0, 0.1), 0 10px 10px -5px rgba(0, 0, 0, 0.04)',
      '2xl': '0 25px 50px -12px rgba(0, 0, 0, 0.25)',
      inner: 'inset 0 2px 4px 0 rgba(0, 0, 0, 0.06)',
    },

    breakpoints: {
      xs: '480px',
      sm: '640px',
      md: '768px',
      lg: '1024px',
      xl: '1280px',
      '2xl': '1536px',
    },

    zIndex: {
      base: 0,
      dropdown: 1000,
      sticky: 1100,
      fixed: 1200,
      modal: 1300,
      popover: 1400,
      tooltip: 1500,
    },

    transitions: {
      fast: '150ms ease-in-out',
      base: '250ms ease-in-out',
      slow: '350ms ease-in-out',
      easing: {
        linear: 'linear',
        in: 'cubic-bezier(0.4, 0, 1, 1)',
        out: 'cubic-bezier(0, 0, 0.2, 1)',
        inOut: 'cubic-bezier(0.4, 0, 0.2, 1)',
      },
    },
  },

  slots: {
    header: {
      component: '@mdhaps/theme-kit/components/Header',
      enabled: true,
      order: 1,
      props: {
        sticky: true,
        transparent: false,
      },
    },
    main: {
      component: '@mdhaps/theme-kit/components/Main',
      enabled: true,
      order: 2,
    },
    footer: {
      component: '@mdhaps/theme-kit/components/Footer',
      enabled: true,
      order: 3,
      props: {
        showSocial: true,
        showCopyright: true,
      },
    },
    sidebar: {
      component: '@mdhaps/theme-kit/components/Sidebar',
      enabled: false,
      order: 0,
      conditions: [
        {
          type: 'route',
          value: '/blog',
          operator: 'startsWith',
        },
      ],
    },
  },

  providers: [
    {
      name: 'content',
      type: 'api',
      config: {
        baseUrl: '/api/content',
        cache: true,
      },
    },
  ],

  settings: {
    darkMode: true,
    rtl: false,
  },
}

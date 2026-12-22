import type { ThemeConfig } from './types';

export function createTheme(config: Partial<ThemeConfig>): ThemeConfig {
  return {
    name: config.name || 'Custom Theme',
    version: config.version || '1.0.0',
    colors: {
      primary: '#6C5CE7',
      secondary: '#00CEC9',
      background: '#1a1a2e',
      surface: '#2d2d44',
      text: '#FFFFFF',
      textMuted: 'rgba(255,255,255,0.7)',
      border: 'rgba(255,255,255,0.1)',
      success: '#2ECC71',
      error: '#E74C3C',
      warning: '#F1C40F',
      info: '#3498DB',
      ...config.colors,
    },
    fonts: {
      sans: 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
      mono: 'Fira Code, monospace',
      ...config.fonts,
    },
    borderRadius: config.borderRadius || '8px',
    shadows: {
      sm: '0 2px 4px rgba(0,0,0,0.1)',
      md: '0 4px 8px rgba(0,0,0,0.2)',
      lg: '0 8px 16px rgba(0,0,0,0.3)',
      xl: '0 16px 32px rgba(0,0,0,0.4)',
      ...config.shadows,
    },
  };
}

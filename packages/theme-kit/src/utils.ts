/**
 * Theme SDK Utilities
 */

import type { ThemeManifest, DesignTokens, ColorTokens } from './types'

/**
 * Merge theme manifests (for extending themes)
 */
export function mergeManifests(
  base: ThemeManifest,
  override: Partial<ThemeManifest>
): ThemeManifest {
  return {
    ...base,
    ...override,
    meta: { ...base.meta, ...override.meta },
    tokens: mergeTokens(base.tokens, override.tokens || {}),
    slots: { ...base.slots, ...override.slots },
    providers: [...(base.providers || []), ...(override.providers || [])],
    settings: { ...base.settings, ...override.settings },
  }
}

/**
 * Deep merge design tokens
 */
function mergeTokens(
  base: DesignTokens,
  override: Partial<DesignTokens>
): DesignTokens {
  return {
    colors: mergeColors(base.colors, override.colors || {}),
    typography: { ...base.typography, ...override.typography },
    spacing: { ...base.spacing, ...override.spacing },
    borderRadius: { ...base.borderRadius, ...override.borderRadius },
    shadows: { ...base.shadows, ...override.shadows },
    breakpoints: { ...base.breakpoints, ...override.breakpoints },
    zIndex: { ...base.zIndex, ...override.zIndex },
    transitions: { ...base.transitions, ...override.transitions },
  } as DesignTokens
}

/**
 * Deep merge color tokens
 */
function mergeColors(
  base: ColorTokens,
  override: Partial<ColorTokens>
): ColorTokens {
  return {
    brand: { ...base.brand, ...override.brand },
    background: { ...base.background, ...override.background },
    text: { ...base.text, ...override.text },
    border: { ...base.border, ...override.border },
    semantic: { ...base.semantic, ...override.semantic },
    custom: { ...base.custom, ...override.custom },
  } as ColorTokens
}

/**
 * Convert theme tokens to CSS variables
 */
export function tokensToCssVars(tokens: DesignTokens): Record<string, string> {
  const vars: Record<string, string> = {}

  // Colors
  vars['--color-primary'] = tokens.colors.brand.primary
  vars['--color-secondary'] = tokens.colors.brand.secondary
  vars['--color-bg-default'] = tokens.colors.background.default
  vars['--color-bg-surface'] = tokens.colors.background.surface
  vars['--color-text-primary'] = tokens.colors.text.primary
  vars['--color-text-secondary'] = tokens.colors.text.secondary
  vars['--color-text-muted'] = tokens.colors.text.muted
  vars['--color-border'] = tokens.colors.border.default

  // Semantic colors
  vars['--color-success'] = tokens.colors.semantic.success
  vars['--color-error'] = tokens.colors.semantic.error
  vars['--color-warning'] = tokens.colors.semantic.warning
  vars['--color-info'] = tokens.colors.semantic.info

  // Typography
  vars['--font-sans'] = tokens.typography.fontFamily.sans
  vars['--font-mono'] = tokens.typography.fontFamily.mono
  vars['--font-size-base'] = tokens.typography.fontSize.base

  // Spacing
  Object.entries(tokens.spacing).forEach(([key, value]) => {
    vars[`--spacing-${key}`] = value
  })

  // Border radius
  Object.entries(tokens.borderRadius).forEach(([key, value]) => {
    vars[`--radius-${key}`] = value
  })

  // Shadows
  Object.entries(tokens.shadows).forEach(([key, value]) => {
    vars[`--shadow-${key}`] = value
  })

  return vars
}

/**
 * Generate CSS from tokens
 */
export function generateThemeCSS(manifest: ThemeManifest): string {
  const vars = tokensToCssVars(manifest.tokens)

  const cssVars = Object.entries(vars)
    .map(([key, value]) => `  ${key}: ${value};`)
    .join('\n')

  return `:root {\n${cssVars}\n}`
}

/**
 * Load theme from JSON file
 */
export async function loadThemeManifest(path: string): Promise<ThemeManifest> {
  const response = await fetch(path)
  if (!response.ok) {
    throw new Error(`Failed to load theme manifest from ${path}`)
  }
  return (await response.json()) as ThemeManifest
}

/**
 * Get slot component by name
 */
export function getSlotComponent(manifest: ThemeManifest, slotName: string): string | null {
  const slot = manifest.slots[slotName]
  return slot?.component || null
}

/**
 * Check if slot is enabled
 */
export function isSlotEnabled(manifest: ThemeManifest, slotName: string): boolean {
  const slot = manifest.slots[slotName]
  return slot?.enabled !== false
}

/**
 * Get slot props
 */
export function getSlotProps(manifest: ThemeManifest, slotName: string): Record<string, any> {
  const slot = manifest.slots[slotName]
  return slot?.props || {}
}

/**
 * Convert manifest to Tailwind config
 */
export function toTailwindConfig(tokens: DesignTokens): any {
  return {
    theme: {
      extend: {
        colors: {
          primary: tokens.colors.brand.primary,
          secondary: tokens.colors.brand.secondary,
          background: tokens.colors.background.default,
          surface: tokens.colors.background.surface,
          success: tokens.colors.semantic.success,
          error: tokens.colors.semantic.error,
          warning: tokens.colors.semantic.warning,
          info: tokens.colors.semantic.info,
        },
        fontFamily: {
          sans: [tokens.typography.fontFamily.sans],
          mono: [tokens.typography.fontFamily.mono],
        },
        fontSize: tokens.typography.fontSize,
        fontWeight: tokens.typography.fontWeight,
        lineHeight: tokens.typography.lineHeight,
        spacing: tokens.spacing,
        borderRadius: tokens.borderRadius,
        boxShadow: tokens.shadows,
        screens: tokens.breakpoints,
        zIndex: tokens.zIndex,
      },
    },
  }
}

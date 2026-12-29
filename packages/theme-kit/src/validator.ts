/**
 * Theme Manifest Validator
 */

import { validateRuntimeManifest } from './runtime-manifest'
import type { ThemeMeta, DesignTokens, ThemeSlots } from './types'

export interface ValidationError {
  path: string
  message: string
  severity: 'error' | 'warning'
}

export interface ValidationResult {
  valid: boolean
  errors: ValidationError[]
  warnings: ValidationError[]
}

/**
 * Validate theme manifest
 */
export function validateManifest(input: unknown): ValidationResult {
  if (
    typeof input !== 'object' || input === null || Array.isArray(input) ||
    'name' in input || 'version' in input || 'requires' in input || 'previewRoutes' in input
  ) return validateRuntimeManifest(input)

  const manifest = input as {
    meta?: Partial<ThemeMeta>
    tokens?: Partial<DesignTokens>
    slots?: Partial<ThemeSlots>
  }
  const errors: ValidationError[] = []
  const warnings: ValidationError[] = []

  // Validate meta
  if (!manifest.meta) {
    errors.push({
      path: 'meta',
      message: 'Missing required field: meta',
      severity: 'error',
    })
  } else {
    validateMeta(manifest.meta, errors, warnings)
  }

  // Validate tokens
  if (!manifest.tokens) {
    errors.push({
      path: 'tokens',
      message: 'Missing required field: tokens',
      severity: 'error',
    })
  } else {
    validateTokens(manifest.tokens, errors, warnings)
  }

  // Validate slots
  if (!manifest.slots) {
    errors.push({
      path: 'slots',
      message: 'Missing required field: slots',
      severity: 'error',
    })
  } else {
    validateSlots(manifest.slots, errors, warnings)
  }

  return {
    valid: errors.length === 0,
    errors,
    warnings,
  }
}

/**
 * Validate meta section
 */
function validateMeta(
  meta: Partial<ThemeMeta>,
  errors: ValidationError[],
  warnings: ValidationError[]
): void {
  if (!meta.name || typeof meta.name !== 'string') {
    errors.push({
      path: 'meta.name',
      message: 'Name is required and must be a string',
      severity: 'error',
    })
  }

  if (!meta.version || typeof meta.version !== 'string') {
    errors.push({
      path: 'meta.version',
      message: 'Version is required and must be a string',
      severity: 'error',
    })
  } else if (!isValidSemVer(meta.version)) {
    warnings.push({
      path: 'meta.version',
      message: 'Version should follow SemVer format (e.g., 1.0.0)',
      severity: 'warning',
    })
  }

  if (!meta.description) {
    warnings.push({
      path: 'meta.description',
      message: 'Description is recommended for better theme discoverability',
      severity: 'warning',
    })
  }

  if (!meta.author) {
    warnings.push({
      path: 'meta.author',
      message: 'Author is recommended',
      severity: 'warning',
    })
  }
}

/**
 * Validate design tokens
 */
function validateTokens(
  tokens: Partial<DesignTokens>,
  errors: ValidationError[],
  warnings: ValidationError[]
): void {
  // Validate colors
  if (!tokens.colors) {
    errors.push({
      path: 'tokens.colors',
      message: 'Colors are required',
      severity: 'error',
    })
  } else {
    if (!tokens.colors.brand?.primary) {
      errors.push({
        path: 'tokens.colors.brand.primary',
        message: 'Primary brand color is required',
        severity: 'error',
      })
    }
    if (!tokens.colors.background?.default) {
      errors.push({
        path: 'tokens.colors.background.default',
        message: 'Default background color is required',
        severity: 'error',
      })
    }
    if (!tokens.colors.text?.primary) {
      errors.push({
        path: 'tokens.colors.text.primary',
        message: 'Primary text color is required',
        severity: 'error',
      })
    }
  }

  // Validate typography
  if (!tokens.typography) {
    errors.push({
      path: 'tokens.typography',
      message: 'Typography is required',
      severity: 'error',
    })
  } else {
    if (!tokens.typography.fontFamily?.sans) {
      errors.push({
        path: 'tokens.typography.fontFamily.sans',
        message: 'Sans-serif font family is required',
        severity: 'error',
      })
    }
  }

  // Validate spacing
  if (!tokens.spacing) {
    errors.push({
      path: 'tokens.spacing',
      message: 'Spacing tokens are required',
      severity: 'error',
    })
  }

  // Validate border radius
  if (!tokens.borderRadius) {
    warnings.push({
      path: 'tokens.borderRadius',
      message: 'Border radius tokens are recommended',
      severity: 'warning',
    })
  }

  // Validate shadows
  if (!tokens.shadows) {
    warnings.push({
      path: 'tokens.shadows',
      message: 'Shadow tokens are recommended',
      severity: 'warning',
    })
  }

  // Validate breakpoints
  if (!tokens.breakpoints) {
    warnings.push({
      path: 'tokens.breakpoints',
      message: 'Breakpoint tokens are recommended for responsive design',
      severity: 'warning',
    })
  }
}

/**
 * Validate slots
 */
function validateSlots(
  slots: Partial<ThemeSlots>,
  errors: ValidationError[],
  warnings: ValidationError[]
): void {
  if (!slots.main) {
    errors.push({
      path: 'slots.main',
      message: 'Main slot is required',
      severity: 'error',
    })
  }

  // Validate each slot
  Object.entries(slots).forEach(([key, slot]) => {
    if (slot && typeof slot === 'object') {
      if (!slot.component || typeof slot.component !== 'string') {
        errors.push({
          path: `slots.${key}.component`,
          message: 'Component path is required and must be a string',
          severity: 'error',
        })
      }

      if (slot.enabled === undefined) {
        warnings.push({
          path: `slots.${key}.enabled`,
          message: 'Enabled flag is recommended',
          severity: 'warning',
        })
      }
    }
  })
}

/**
 * Check if version follows SemVer
 */
function isValidSemVer(version: string): boolean {
  const semverRegex = /^(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$/
  return semverRegex.test(version)
}

/**
 * Validate color format
 */
export function isValidColor(color: string): boolean {
  // Hex colors
  if (/^#([A-Fa-f0-9]{6}|[A-Fa-f0-9]{3}|[A-Fa-f0-9]{8})$/.test(color)) {
    return true
  }

  // RGB/RGBA
  if (/^rgba?\(\s*\d+\s*,\s*\d+\s*,\s*\d+\s*(,\s*[\d.]+\s*)?\)$/.test(color)) {
    return true
  }

  // HSL/HSLA
  if (/^hsla?\(\s*\d+\s*,\s*\d+%\s*,\s*\d+%\s*(,\s*[\d.]+\s*)?\)$/.test(color)) {
    return true
  }

  return false
}

/**
 * Format validation result for console
 */
export function formatValidationResult(result: ValidationResult): string {
  const lines: string[] = []

  if (result.valid) {
    lines.push('✅ Theme manifest is valid')
  } else {
    lines.push('❌ Theme manifest validation failed')
  }

  if (result.errors.length > 0) {
    lines.push('\nErrors:')
    result.errors.forEach(error => {
      lines.push(`  - [${error.path}] ${error.message}`)
    })
  }

  if (result.warnings.length > 0) {
    lines.push('\nWarnings:')
    result.warnings.forEach(warning => {
      lines.push(`  - [${warning.path}] ${warning.message}`)
    })
  }

  return lines.join('\n')
}

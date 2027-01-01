/**
 * Theme Manifest - полное описание темы
 */
export interface ThemeManifest {
  /** Метаданные темы */
  meta: ThemeMeta

  /** Дизайн токены */
  tokens: DesignTokens

  /** Слоты для компонентов */
  slots: ThemeSlots

  /** Data providers */
  providers?: DataProvider[]

  /** Настройки темы */
  settings?: ThemeSettings
}

/**
 * Метаданные темы
 */
export interface ThemeMeta {
  /** Название темы */
  name: string

  /** Версия (SemVer) */
  version: string

  /** Описание */
  description?: string

  /** Автор */
  author?: string

  /** Лицензия */
  license?: string

  /** Homepage/репозиторий */
  homepage?: string

  /** Скриншоты */
  screenshots?: string[]

  /** Теги */
  tags?: string[]

  /** Минимальная версия MDHAPS */
  mdhapsVersion?: string
}

/**
 * Дизайн токены
 */
export interface DesignTokens {
  /** Цвета */
  colors: ColorTokens

  /** Типография */
  typography: TypographyTokens

  /** Отступы */
  spacing: SpacingTokens

  /** Скругления */
  borderRadius: BorderRadiusTokens

  /** Тени */
  shadows: ShadowTokens

  /** Breakpoints */
  breakpoints: BreakpointTokens

  /** Z-index */
  zIndex?: ZIndexTokens

  /** Transitions */
  transitions?: TransitionTokens
}

/**
 * Цветовые токены
 */
export interface ColorTokens {
  /** Brand colors */
  brand: {
    primary: string
    secondary: string
    accent?: string
  }

  /** Background colors */
  background: {
    default: string
    surface: string
    elevated?: string
    overlay?: string
  }

  /** Text colors */
  text: {
    primary: string
    secondary: string
    muted: string
    disabled?: string
    inverse?: string
  }

  /** Border colors */
  border: {
    default: string
    muted: string
    focus?: string
  }

  /** Semantic colors */
  semantic: {
    success: string
    error: string
    warning: string
    info: string
  }

  /** Custom colors */
  custom?: Record<string, string>
}

/**
 * Типографические токены
 */
export interface TypographyTokens {
  /** Font families */
  fontFamily: {
    sans: string
    serif?: string
    mono: string
    heading?: string
  }

  /** Font sizes */
  fontSize: {
    xs: string
    sm: string
    base: string
    lg: string
    xl: string
    '2xl': string
    '3xl': string
    '4xl': string
    '5xl': string
    '6xl': string
  }

  /** Font weights */
  fontWeight: {
    light: number
    normal: number
    medium: number
    semibold: number
    bold: number
  }

  /** Line heights */
  lineHeight: {
    tight: number
    normal: number
    relaxed: number
    loose: number
  }

  /** Letter spacing */
  letterSpacing?: {
    tight: string
    normal: string
    wide: string
  }
}

/**
 * Отступы
 */
export interface SpacingTokens {
  0: string
  1: string
  2: string
  3: string
  4: string
  5: string
  6: string
  8: string
  10: string
  12: string
  16: string
  20: string
  24: string
  32: string
  40: string
  48: string
  56: string
  64: string
  [key: string]: string
}

/**
 * Скругления
 */
export interface BorderRadiusTokens {
  none: string
  sm: string
  base: string
  md: string
  lg: string
  xl: string
  '2xl': string
  '3xl': string
  full: string
}

/**
 * Тени
 */
export interface ShadowTokens {
  none: string
  sm: string
  base: string
  md: string
  lg: string
  xl: string
  '2xl': string
  inner: string
}

/**
 * Breakpoints
 */
export interface BreakpointTokens {
  xs: string
  sm: string
  md: string
  lg: string
  xl: string
  '2xl': string
}

/**
 * Z-index
 */
export interface ZIndexTokens {
  base: number
  dropdown: number
  sticky: number
  fixed: number
  modal: number
  popover: number
  tooltip: number
}

/**
 * Transitions
 */
export interface TransitionTokens {
  fast: string
  base: string
  slow: string
  easing: {
    linear: string
    in: string
    out: string
    inOut: string
  }
}

/**
 * Слоты темы - зоны для компонентов
 */
export interface ThemeSlots {
  /** Header slot */
  header?: SlotConfig

  /** Main content slot */
  main: SlotConfig

  /** Footer slot */
  footer?: SlotConfig

  /** Sidebar slot */
  sidebar?: SlotConfig

  /** Additional custom slots */
  [key: string]: SlotConfig | undefined
}

/**
 * Конфигурация слота
 */
export interface SlotConfig {
  /** Component path */
  component: string

  /** Props для компонента */
  props?: Record<string, unknown>

  /** Enabled/disabled */
  enabled?: boolean

  /** Order */
  order?: number

  /** Условия отображения */
  conditions?: SlotCondition[]
}

/**
 * Условие отображения слота
 */
export interface SlotCondition {
  /** Тип условия */
  type: 'route' | 'auth' | 'custom'

  /** Значение */
  value: string | boolean

  /** Оператор */
  operator?: 'equals' | 'contains' | 'startsWith' | 'endsWith'
}

/**
 * Data provider
 */
export interface DataProvider {
  /** Provider name */
  name: string

  /** Provider type */
  type: 'api' | 'static' | 'custom'

  /** Config */
  config: Record<string, unknown>
}

/**
 * Настройки темы
 */
export interface ThemeSettings {
  /** Dark mode support */
  darkMode?: boolean

  /** RTL support */
  rtl?: boolean

  /** Custom CSS */
  customCss?: string

  /** Custom JS */
  customJs?: string

  /** Additional settings */
  [key: string]: unknown
}

/**
 * Legacy ThemeConfig для обратной совместимости
 */
export interface ThemeConfig {
  name: string
  version: string
  colors: ThemeColors
  fonts: ThemeFonts
  borderRadius: string
  shadows: ThemeShadows
}

export interface ThemeColors {
  primary: string
  secondary: string
  background: string
  surface: string
  text: string
  textMuted: string
  border: string
  success: string
  error: string
  warning: string
  info: string
}

export interface ThemeFonts {
  sans: string
  mono: string
}

export interface ThemeShadows {
  sm: string
  md: string
  lg: string
  xl: string
}

# @mdhaps/theme-kit

Theme SDK для MDHAPS CMS - инструменты для создания и валидации тем.

## ✨ Возможности

- ✅ **JSON манифест темы** с метаданными
- ✅ **Design Tokens** (цвета, типография, spacing, shadows, breakpoints)
- ✅ **Slots System** (Header/Main/Footer/Sidebar + кастомные)
- ✅ **TypeScript типы** для type-safe разработки
- ✅ **Валидация манифеста** с подробными ошибками
- ✅ **Утилиты** для работы с темами
- ✅ **Демо-тема** как reference

## 📦 Установка

```bash
npm install @mdhaps/theme-kit
# or
pnpm add @mdhaps/theme-kit
```

## 🚀 Quick Start

### Проверка файла темы

В созданном проекте файл `theme.json` описывает работу темы с CMS. Тип `RuntimeThemeManifest` задаёт его структуру. Параметры оформления и слоты компонентов хранятся отдельно в `ThemeManifest`. Функция `validateManifest` распознаёт оба формата.

```typescript
import { readFile } from 'node:fs/promises'
import { validateRuntimeManifest, formatValidationResult } from '@mdhaps/theme-kit'

const file = JSON.parse(await readFile('theme.json', 'utf8'))
const result = validateRuntimeManifest(file)
console.log(formatValidationResult(result))
if (!result.valid) process.exitCode = 1
```

Локальная проверка находит ошибки в диапазонах версий, языках и путях предпросмотра. Перед загрузкой примеров выполните `pnpm cms:check` в созданном проекте. Команда сверит требования с версиями и возможностями конкретной установки.

### Использование демо-темы

```typescript
import { defaultManifest, generateThemeCSS } from '@mdhaps/theme-kit'

// Generate CSS
const css = generateThemeCSS(defaultManifest)

// Use tokens
const primaryColor = defaultManifest.tokens.colors.brand.primary
```

### Создание своей темы

```typescript
import type { ThemeManifest } from '@mdhaps/theme-kit'

const myTheme: ThemeManifest = {
  meta: {
    name: 'My Theme',
    version: '1.0.0',
    description: 'Custom theme',
    author: 'Your Name'
  },
  tokens: {
    colors: {
      brand: { primary: '#6C5CE7', secondary: '#00CEC9' },
      background: { default: '#1a1a2e', surface: '#2d2d44' },
      text: { primary: '#fff', secondary: '#ccc', muted: '#999' },
      border: { default: '#333', muted: '#222' },
      semantic: {
        success: '#2ECC71',
        error: '#E74C3C',
        warning: '#F1C40F',
        info: '#3498DB'
      }
    },
    typography: {
      fontFamily: { sans: 'Inter, sans-serif', mono: 'Fira Code, monospace' },
      fontSize: {
        xs: '0.75rem', sm: '0.875rem', base: '1rem',
        lg: '1.125rem', xl: '1.25rem', '2xl': '1.5rem',
        '3xl': '1.875rem', '4xl': '2.25rem', '5xl': '3rem', '6xl': '3.75rem'
      },
      fontWeight: { light: 300, normal: 400, medium: 500, semibold: 600, bold: 700 },
      lineHeight: { tight: 1.2, normal: 1.5, relaxed: 1.75, loose: 2 }
    },
    spacing: {
      0: '0', 1: '0.25rem', 2: '0.5rem', 3: '0.75rem', 4: '1rem',
      6: '1.5rem', 8: '2rem', 12: '3rem', 16: '4rem'
    },
    borderRadius: {
      none: '0', sm: '0.25rem', base: '0.375rem', md: '0.5rem',
      lg: '0.75rem', xl: '1rem', '2xl': '1.5rem', '3xl': '2rem', full: '9999px'
    },
    shadows: {
      none: 'none', sm: '0 1px 2px rgba(0,0,0,0.05)',
      base: '0 1px 3px rgba(0,0,0,0.1)', md: '0 4px 6px rgba(0,0,0,0.1)',
      lg: '0 10px 15px rgba(0,0,0,0.1)', xl: '0 20px 25px rgba(0,0,0,0.1)',
      '2xl': '0 25px 50px rgba(0,0,0,0.25)', inner: 'inset 0 2px 4px rgba(0,0,0,0.06)'
    },
    breakpoints: {
      xs: '480px', sm: '640px', md: '768px',
      lg: '1024px', xl: '1280px', '2xl': '1536px'
    }
  },
  slots: {
    header: {
      component: '@my-theme/Header',
      enabled: true,
      props: { sticky: true }
    },
    main: {
      component: '@my-theme/Main',
      enabled: true
    },
    footer: {
      component: '@my-theme/Footer',
      enabled: true
    }
  }
}
```

### Валидация темы

```typescript
import { validateManifest, formatValidationResult } from '@mdhaps/theme-kit'

const result = validateManifest(myTheme)

if (!result.valid) {
  console.error(formatValidationResult(result))
}
```

## 📚 API

### Types

```typescript
import type {
  ThemeManifest,
  ThemeMeta,
  DesignTokens,
  ColorTokens,
  TypographyTokens,
  ThemeSlots,
  SlotConfig
} from '@mdhaps/theme-kit'
```

### Валидация

```typescript
import { validateManifest, formatValidationResult, isValidColor } from '@mdhaps/theme-kit'

// Validate manifest
const result = validateManifest(manifest)

// Format result
console.log(formatValidationResult(result))

// Validate color
isValidColor('#6C5CE7') // true
```

### Утилиты

```typescript
import {
  mergeManifests,
  tokensToCssVars,
  generateThemeCSS,
  toTailwindConfig,
  getSlotComponent,
  isSlotEnabled,
  getSlotProps
} from '@mdhaps/theme-kit'

// Extend theme
const extended = mergeManifests(baseTheme, overrides)

// Generate CSS variables
const vars = tokensToCssVars(theme.tokens)

// Generate CSS
const css = generateThemeCSS(theme)

// Convert to Tailwind
const tailwind = toTailwindConfig(theme.tokens)

// Slot utilities
const component = getSlotComponent(theme, 'header')
const enabled = isSlotEnabled(theme, 'header')
const props = getSlotProps(theme, 'header')
// Read custom fields only after checking their type.
const logo = typeof props.logo === 'string' ? props.logo : '/logo.svg'
```

## 🎨 Design Tokens

### Colors

```typescript
{
  brand: { primary, secondary, accent },
  background: { default, surface, elevated, overlay },
  text: { primary, secondary, muted, disabled, inverse },
  border: { default, muted, focus },
  semantic: { success, error, warning, info },
  custom: { [key: string]: string }
}
```

### Typography

```typescript
{
  fontFamily: { sans, serif, mono, heading },
  fontSize: { xs, sm, base, lg, xl, 2xl, 3xl, 4xl, 5xl, 6xl },
  fontWeight: { light, normal, medium, semibold, bold },
  lineHeight: { tight, normal, relaxed, loose },
  letterSpacing: { tight, normal, wide }
}
```

### Spacing

Поддерживает значения: `0, 1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 32, 40, 48, 56, 64`

### Border Radius

Поддерживает: `none, sm, base, md, lg, xl, 2xl, 3xl, full`

### Shadows

Поддерживает: `none, sm, base, md, lg, xl, 2xl, inner`

### Breakpoints

Поддерживает: `xs, sm, md, lg, xl, 2xl`

## 🎯 Slots

### Встроенные слоты

- `header` - Шапка сайта
- `main` - Основной контент (обязательный)
- `footer` - Подвал
- `sidebar` - Боковая панель

### Конфигурация слота

```typescript
{
  component: string,        // Путь к компоненту
  enabled?: boolean,        // Включен/выключен
  order?: number,           // Порядок
  props?: Record<string, unknown>, // Props
  conditions?: SlotCondition[] // Условия показа
}
```

### Условия

```typescript
{
  type: 'route' | 'auth' | 'custom',
  value: string | boolean,
  operator?: 'equals' | 'contains' | 'startsWith' | 'endsWith'
}
```

## 📖 Документация

Полная документация: [docs/ru/themes.md](../../docs/ru/themes.md)

## 🤝 Contributing

См. [CONTRIBUTING.md](../../CONTRIBUTING.md)

## 📄 License

MIT

#!/usr/bin/env node
/**
 * create-cms-theme
 * CLI для создания тем MDHAPS
 */

import { execSync } from 'child_process';
import path from 'path';

import { input, select, confirm } from '@inquirer/prompts';
import chalk from 'chalk';
import fs from 'fs-extra';

interface ThemeConfig {
  name: string;
  displayName: string;
  description: string;
  author: string;
  license: string;
  template: 'minimal' | 'blog' | 'ecommerce';
  typescript: boolean;
  tailwind: boolean;
}

const TEMPLATES = {
  minimal: {
    name: 'Minimal',
    description: 'Простая тема с базовыми компонентами',
  },
  blog: {
    name: 'Blog',
    description: 'Тема для блога с постами и категориями',
  },
  ecommerce: {
    name: 'E-commerce',
    description: 'Тема для интернет-магазина',
  },
};

async function main() {
  console.log(chalk.bold.cyan('\n🎨 MDHAPS Theme Generator\n'));

  try {
    if (process.argv[2] === '--defaults') {
      const name = process.argv[3];
      if (!name || !/^[a-z0-9][a-z0-9-]*$/.test(name)) throw new Error('Expected theme name');
      const dir = path.resolve(name);
      await fs.mkdir(dir);
      await createThemeStructure(dir, {
        name,
        displayName: name,
        description: 'A new MDHAPS theme',
        author: '',
        license: 'MIT',
        template: 'minimal',
        typescript: !process.argv.includes('--javascript'),
        tailwind: !process.argv.includes('--no-tailwind'),
      });
      return;
    }
    // Сбор информации о теме
    const config: ThemeConfig = {
      name: await input({
        message: 'Theme name (kebab-case):',
        validate: (value) => {
          if (!value) return 'Name is required';
          if (!/^[a-z0-9-]+$/.test(value)) {
            return 'Name must be kebab-case (lowercase, numbers, hyphens)';
          }
          return true;
        },
      }),

      displayName: await input({
        message: 'Display name:',
      }),

      description: await input({
        message: 'Description:',
        default: 'A beautiful MDHAPS theme',
      }),

      author: await input({
        message: 'Author:',
      }),

      license: await select({
        message: 'License:',
        choices: [
          { name: 'MIT', value: 'MIT' },
          { name: 'Apache-2.0', value: 'Apache-2.0' },
          { name: 'GPL-3.0', value: 'GPL-3.0' },
          { name: 'ISC', value: 'ISC' },
        ],
      }),

      template: await select({
        message: 'Select template:',
        choices: Object.entries(TEMPLATES).map(([value, { name, description }]) => ({
          name: `${name} - ${description}`,
          value: value as ThemeConfig['template'],
        })),
      }),

      typescript: await confirm({
        message: 'Use TypeScript?',
        default: true,
      }),

      tailwind: await confirm({
        message: 'Use Tailwind CSS?',
        default: true,
      }),
    };

    // Создание директории темы
    const themePath = path.join(process.cwd(), config.name);

    if (fs.existsSync(themePath)) {
      const overwrite = await confirm({
        message: `Directory "${config.name}" already exists. Overwrite?`,
        default: false,
      });

      if (!overwrite) {
        console.log(chalk.yellow('\n❌ Cancelled'));
        process.exit(0);
      }

      fs.removeSync(themePath);
    }

    console.log(chalk.cyan('\n📦 Creating theme structure...\n'));

    // Создание структуры темы
    await createThemeStructure(themePath, config);

    // Установка зависимостей
    console.log(chalk.cyan('\n📥 Installing dependencies...\n'));

    process.chdir(themePath);
    execSync('pnpm install', { stdio: 'inherit' });

    // Успех!
    console.log(chalk.green('\n✅ Theme created successfully!\n'));
    console.log(chalk.bold('Next steps:'));
    console.log(chalk.gray(`  cd ${config.name}`));
    console.log(chalk.gray('  pnpm dev'));
    console.log();
  } catch (error) {
    if (error instanceof Error) {
      console.error(chalk.red('\n❌ Error:'), error.message);
    }
    process.exit(1);
  }
}

async function createThemeStructure(themePath: string, config: ThemeConfig) {
  const ext = config.typescript ? 'tsx' : 'jsx';

  // Создание директорий
  const dirs = ['src/app', 'src/components', 'src/layouts', 'src/styles', 'public/assets'];

  dirs.forEach((dir) => {
    fs.ensureDirSync(path.join(themePath, dir));
  });

  // package.json
  const packageJson: { devDependencies: Record<string, string>; [key: string]: unknown } = {
    name: config.name,
    version: '0.1.0',
    description: config.description,
    author: config.author,
    license: config.license,
    private: true,
    engines: { node: '>=24.24.0 <25' },
    packageManager: 'pnpm@8.15.0',
    scripts: {
      dev: 'next dev --webpack',
      build: 'next build --webpack',
      start: 'next start',
      'build:theme': 'next build --webpack',
      lint: 'eslint src --ext .ts,.tsx,.jsx,.js',
    },
    dependencies: {
      next: '16.5.3',
      react: '19.3.1',
      'react-dom': '19.3.1',
    },
    devDependencies: {
      eslint: '^9.39.0',
      'eslint-config-next': '16.5.3',
      ...(config.typescript
        ? {
            '@types/node': '^24.0.0',
            '@types/react': '19.3.4',
            '@types/react-dom': '19.3.0',
            typescript: '^5.3.3',
          }
        : {}),
    },
  };
  fs.writeFileSync(
    path.join(themePath, 'eslint.config.mjs'),
    "import next from 'eslint-config-next/core-web-vitals';\nexport default [...next];\n"
  );

  if (config.tailwind) {
    packageJson.devDependencies = {
      ...packageJson.devDependencies,
      tailwindcss: '^3.4.0',
      autoprefixer: '^10.4.0',
      postcss: '^8.4.0',
    };
  }

  fs.writeJsonSync(path.join(themePath, 'package.json'), packageJson, { spaces: 2 });

  // theme.json
  const themeJson = {
    name: config.name,
    displayName: config.displayName,
    description: config.description,
    version: '0.1.0',
    author: config.author,
    license: config.license,
    mdhapsVersion: '^1.0.0',
    pageBlocks: [],
    layouts: {
      default: 'src/layouts/DefaultLayout',
    },
    slots: {
      header: 'src/components/Header',
      footer: 'src/components/Footer',
    },
    tokens: {
      colors: {
        primary: '#6366f1',
        secondary: '#8b5cf6',
        background: '#ffffff',
        text: '#1f2937',
      },
      typography: {
        fontFamily: 'Inter, system-ui, sans-serif',
        fontSize: {
          base: '16px',
          h1: '2.5rem',
          h2: '2rem',
          h3: '1.5rem',
        },
      },
      spacing: {
        container: '1200px',
        section: '4rem',
      },
    },
  };

  fs.writeJsonSync(path.join(themePath, 'theme.json'), themeJson, { spaces: 2 });

  // tsconfig.json
  if (config.typescript) {
    const tsConfig = {
      compilerOptions: {
        target: 'ES2020',
        lib: ['ES2020', 'DOM', 'DOM.Iterable'],
        jsx: 'react-jsx',
        module: 'ESNext',
        moduleResolution: 'bundler',
        resolveJsonModule: true,
        allowImportingTsExtensions: true,
        isolatedModules: true,
        noEmit: true,
        strict: true,
        skipLibCheck: true,
        esModuleInterop: true,
        paths: {
          '@/*': ['./src/*'],
        },
      },
      include: ['next-env.d.ts', 'src', '.next/types/**/*.ts', '.next/dev/types/**/*.ts'],
      exclude: ['node_modules', 'dist'],
    };

    fs.writeJsonSync(path.join(themePath, 'tsconfig.json'), tsConfig, { spaces: 2 });
  }

  // Tailwind config
  if (config.tailwind) {
    const tailwindConfig = `/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ['./src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        primary: '#6366f1',
        secondary: '#8b5cf6',
      },
    },
  },
  plugins: [],
};
`;
    fs.writeFileSync(path.join(themePath, 'tailwind.config.js'), tailwindConfig);

    const postcssConfig = `module.exports = {
  plugins: {
    tailwindcss: {},
    autoprefixer: {},
  },
};
`;
    fs.writeFileSync(path.join(themePath, 'postcss.config.js'), postcssConfig);
  }

  // README.md
  const readme = `# ${config.displayName}

${config.description}

## Installation

\`\`\`bash
pnpm install
\`\`\`

## Development

\`\`\`bash
pnpm dev
\`\`\`

## Build

\`\`\`bash
pnpm build
\`\`\`

## Theme Structure

- \`src/components/\` - React components
- \`src/layouts/\` - Page layouts
- \`src/styles/\` - Global styles
- \`theme.json\` - Theme configuration

## License

${config.license}
`;

  fs.writeFileSync(path.join(themePath, 'README.md'), readme);

  // Создание компонентов из шаблона
  await createTemplateFiles(themePath, config, ext);
}

async function createTemplateFiles(themePath: string, config: ThemeConfig, ext: string) {
  // Header component
  const headerContent = `export const Header = () => {
  return (
    <header className="bg-white shadow">
      <div className="container mx-auto px-4 py-6">
        <h1 className="text-2xl font-bold">
          {${JSON.stringify(config.displayName)}}
        </h1>
      </div>
    </header>
  );
};
`;

  fs.writeFileSync(path.join(themePath, `src/components/Header.${ext}`), headerContent);

  // Footer component
  const footerContent = `export const Footer = () => {
  return (
    <footer className="bg-gray-100 mt-auto">
      <div className="container mx-auto px-4 py-6 text-center text-gray-600">
        <p>© {new Date().getFullYear()} {${JSON.stringify(config.displayName)}}</p>
      </div>
    </footer>
  );
};
`;

  fs.writeFileSync(path.join(themePath, `src/components/Footer.${ext}`), footerContent);

  // Default layout
  const props = config.typescript ? ': { children: import("react").ReactNode }' : '';
  const layoutContent = `
import { Header } from '../components/Header';
import { Footer } from '../components/Footer';

export const DefaultLayout = ({ children }${props}) => {
  return (
    <div className="flex flex-col min-h-screen">
      <Header />
      <main className="flex-grow container mx-auto px-4 py-8">
        {children}
      </main>
      <Footer />
    </div>
  );
};
`;

  fs.writeFileSync(path.join(themePath, `src/layouts/DefaultLayout.${ext}`), layoutContent);

  // Global styles
  const stylesContent = config.tailwind
    ? `@tailwind base;
@tailwind components;
@tailwind utilities;

:root {
  --primary: #6366f1;
  --secondary: #8b5cf6;
}
`
    : `:root {
  --primary: #6366f1;
  --secondary: #8b5cf6;
}

body {
  font-family: Inter, system-ui, sans-serif;
  margin: 0;
  padding: 0;
}
`;

  fs.writeFileSync(path.join(themePath, 'src/styles/globals.css'), stylesContent);

  fs.writeFileSync(
    path.join(themePath, `src/app/layout.${ext}`),
    `import '../styles/globals.css';
import { DefaultLayout } from '../layouts/DefaultLayout';

export default function Layout({children}${props}) {
  return <html lang="en"><body><DefaultLayout>{children}</DefaultLayout></body></html>;
}
`
  );
  fs.writeFileSync(
    path.join(themePath, `src/app/page.${ext}`),
    `export default function Home() {
  return <p>{${JSON.stringify(config.description)}}</p>;
}
`
  );

  // Index file
  const indexContent = `export { Header } from './components/Header';
export { Footer } from './components/Footer';
export { DefaultLayout } from './layouts/DefaultLayout';
`;

  fs.writeFileSync(path.join(themePath, `src/index.${ext === 'tsx' ? 'ts' : 'js'}`), indexContent);
}

main();

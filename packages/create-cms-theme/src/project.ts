import { mkdtemp, readdir, rm, rename, mkdir } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import fs from 'fs-extra';

export const starters = [
  { id: 'agency', title: 'Service agency', kind: 'service', route: 'services' },
  { id: 'journal', title: 'Publication', kind: 'article', route: 'articles' },
  { id: 'catalog', title: 'Product catalog with inquiries', kind: 'product', route: 'products' },
] as const;
type Starter = (typeof starters)[number]['id'];
export interface Project {
  name: string;
  starter: Starter;
  displayName: string;
  description: string;
  author: string;
  license: string;
  typescript: boolean;
  tailwind: boolean;
}

const templates = fileURLToPath(new URL('../templates/', import.meta.url));

export function isName(name: string) {
  return (
    /^[a-z0-9][a-z0-9-]{0,62}$/.test(name) &&
    !/^(?:con|prn|aux|nul|com[0-9]|lpt[0-9]|node_modules|favicon|admin|api|uploads)$/.test(name)
  );
}

export function defaults(name: string, starter: Starter): Project {
  if (!isName(name))
    throw new Error('Invalid theme name. Use lowercase letters, numbers and hyphens.');
  return {
    name,
    starter,
    displayName: name,
    description: 'An MDHAPS theme',
    author: '',
    license: 'MIT',
    typescript: true,
    tailwind: true,
  };
}

export function parseOptions(args: string[]): Project {
  if (args[0] !== '--defaults' || !args[1])
    throw new Error('Expected --defaults <directory>. See --help.');
  const options = defaults(args[1], 'agency');
  let selected = false;
  for (let i = 2; i < args.length; i++) {
    const flag = args[i];
    if (flag === '--javascript') options.typescript = false;
    else if (flag === '--no-tailwind') options.tailwind = false;
    else if (flag === '--starter' && !selected) {
      const id = args[++i];
      const starter = starters.find((item) => item.id === id);
      if (!starter) throw new Error('Choose a starter: agency, journal or catalog.');
      selected = true;
      options.starter = starter.id;
    } else throw new Error('Unknown or duplicate argument: ' + flag);
  }
  return options;
}

function manifest(config: Project) {
  return {
    name: config.name,
    version: '0.1.0',
    private: true,
    description: config.description,
    author: config.author,
    license: config.license,
    engines: { node: '>=24.24.0 <25' },
    packageManager: 'pnpm@8.15.0',
    scripts: {
      dev: 'next dev --webpack',
      build: 'next build --webpack',
      start: 'next start',
      'build:theme': 'next build --webpack',
      lint: 'eslint src',
      'cms:check': 'node tools/starter.mjs check',
      'cms:apply': 'node tools/starter.mjs apply',
      'cms:remove': 'node tools/starter.mjs remove',
    },
    dependencies: { next: '16.5.3', react: '19.3.1', 'react-dom': '19.3.1' },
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
      ...(config.tailwind
        ? { tailwindcss: '^3.4.0', autoprefixer: '^10.4.0', postcss: '^8.4.0' }
        : {}),
    },
  };
}

const tsconfig = {
  compilerOptions: {
    target: 'ES2022',
    lib: ['DOM', 'DOM.Iterable', 'ESNext'],
    allowJs: true,
    skipLibCheck: true,
    strict: true,
    noEmit: true,
    esModuleInterop: true,
    module: 'ESNext',
    moduleResolution: 'bundler',
    resolveJsonModule: true,
    isolatedModules: true,
    jsx: 'react-jsx',
    incremental: true,
    plugins: [{ name: 'next' }],
    paths: { '@/*': ['./src/*'] },
  },
  include: ['next-env.d.ts', 'src/**/*', '.next/types/**/*.ts', '.next/dev/types/**/*.ts'],
  exclude: ['node_modules'],
};

async function copySource(from: string, to: string, config: Project) {
  await mkdir(to, { recursive: true });
  for (const entry of await readdir(from, { withFileTypes: true })) {
    const name = entry.name;
    if (name.startsWith('.') || name === 'node_modules') continue;
    const source = path.join(from, name);
    if (entry.isDirectory()) {
      await copySource(source, path.join(to, name), config);
      continue;
    }
    if (!entry.isFile() || !/\.(?:js|jsx|mjs|css|svg|json)$/.test(name))
      throw new Error('Unexpected starter asset: ' + name);
    let text = (await fs.readFile(source, 'utf8')).replaceAll('__STARTER__', config.starter);
    let output = name;
    if (name.endsWith('.jsx') && /^(page|layout|not-found)\.jsx$/.test(name)) {
      text = text
        .replace(/\/\*ts:([\s\S]*?)\*\//g, config.typescript ? '$1' : '')
        .replace(/\/\*(:\s*(?:PageProps|LayoutProps))\s*\*\//g, config.typescript ? '$1' : '');
      if (config.typescript) output = name.slice(0, -4) + '.tsx';
    }
    if (config.tailwind && name === 'globals.css') text += '\n@tailwind utilities;\n';
    await fs.writeFile(path.join(to, output), text);
  }
}

async function populate(dir: string, config: Project) {
  const starter = starters.find((s) => s.id === config.starter);
  if (!starter) throw new Error('Unknown starter');
  const data = await fs.readJson(path.join(templates, 'data', starter.id + '.json'));
  if (
    data.starter !== starter.id ||
    data.type !== starter.kind ||
    !data.items?.length ||
    !data.locales?.length
  )
    throw new Error('Invalid starter data: ' + starter.id);
  const json = (name: string, value: unknown) =>
    fs.writeJson(path.join(dir, name), value, { spaces: 2 });
  await copySource(path.join(templates, 'site'), dir, config);
  await copySource(path.join(templates, 'tools'), path.join(dir, 'tools'), config);
  await json('starter.json', data);
  await json('package.json', manifest(config));
  await json('theme.json', {
    name: config.name,
    displayName: config.displayName,
    description: config.description,
    author: config.author,
    license: config.license,
    version: '0.1.0',
    requires: {
      cms: '>=1.8.0 <2.0.0',
      api: '>=1.8.0 <2.0.0',
      sdk: '>=1.0.0 <2.0.0',
      capabilities: ['content', 'i18n', 'forms', 'previewRoutes'],
    },
    locales: data.locales,
    pageBlocks: [],
    reservedSlugs: ['api', 'admin', 'uploads', starter.route],
    previewRoutes: {
      [data.homeType]: '/[locale]/[slug]',
      [starter.kind]: '/[locale]/' + starter.route + '/[slug]',
    },
  });
  if (config.typescript) await json('tsconfig.json', tsconfig);
  if (config.tailwind) {
    await fs.writeFile(
      path.join(dir, 'tailwind.config.js'),
      "module.exports = { content: ['./src/**/*.{js,jsx,ts,tsx}'], corePlugins: { preflight: false } };\n"
    );
    await fs.writeFile(
      path.join(dir, 'postcss.config.js'),
      'module.exports = { plugins: { tailwindcss: {}, autoprefixer: {} } };\n'
    );
  }
  await fs.writeFile(
    path.join(dir, 'next.config.mjs'),
    "export default {\n  poweredByHeader: false,\n  async headers() {\n    return [{source:'/:path*',headers:[{key:'Referrer-Policy',value:'no-referrer'}]}];\n  },\n};\n"
  );
  await fs.writeFile(
    path.join(dir, 'eslint.config.mjs'),
    "import next from 'eslint-config-next/core-web-vitals';\nexport default [...next];\n"
  );
  await fs.writeFile(
    path.join(dir, '.env.example'),
    '# Leave the API unset to browse the local examples.\n# MDHAPS_API_URL=http://127.0.0.1:8020/api\nMDHAPS_SITE_URL=http://localhost:3000\n'
  );
  await fs.writeFile(
    path.join(dir, '.gitignore'),
    'node_modules/\n.next/\ndist/\n.env*\n!.env.example\n.mdhaps-starter*\n*.tsbuildinfo\nnext-env.d.ts\n'
  );
  const manual = await fs.readFile(path.join(templates, 'README.md'), 'utf8');
  await fs.writeFile(
    path.join(dir, 'README.md'),
    manual
      .replaceAll('__NAME__', config.name)
      .replaceAll('__STARTER__', starter.id)
      .replaceAll('__ROUTE__', starter.route)
  );
}

/** Stage new files out of sight. Never clear or merge into a directory supplied by the user. */
export async function createProject(dir: string, config: Project) {
  if (!isName(config.name) || path.basename(dir) !== config.name)
    throw new Error('Invalid output directory');
  const parent = path.dirname(dir);
  const work = await mkdtemp(path.join(parent, '.mdhaps-create-'));
  try {
    await populate(work, config);
    // Reserve the destination exclusively. rename alone could replace an empty directory on POSIX.
    await mkdir(dir);
    for (const name of await readdir(work))
      await rename(path.join(work, name), path.join(dir, name));
  } finally {
    await rm(work, { recursive: true, force: true });
  }
}

#!/usr/bin/env node

import { execFileSync } from 'node:child_process';
import path from 'node:path';

import { confirm, input, select } from '@inquirer/prompts';
import chalk from 'chalk';

import {
  createProject,
  defaults,
  isName,
  parseOptions,
  starters,
  type Project,
} from './project.js';

async function promptProject(): Promise<Project> {
  const starter = await select({
    message: 'Starting project',
    choices: starters.map((s) => ({ name: s.title, value: s.id })),
  });
  const name = await input({
    message: 'Directory and theme ID',
    validate: (value) =>
      isName(value) || 'Use a short lowercase name with letters, digits and hyphens.',
  });
  return {
    ...defaults(name, starter),
    displayName: await input({ message: 'Display name', default: name }),
    description: await input({ message: 'Description', default: 'An MDHAPS theme' }),
    author: await input({ message: 'Author' }),
    license: await select({
      message: 'License',
      choices: ['MIT', 'Apache-2.0', 'GPL-3.0', 'ISC'].map((value) => ({ name: value, value })),
    }),
    typescript: await confirm({ message: 'Use TypeScript?', default: true }),
    tailwind: await confirm({ message: 'Include Tailwind CSS utilities?', default: true }),
  };
}

async function main(args: string[]) {
  if (args.includes('--help') || args.includes('-h') || args.includes('--list')) {
    console.log(
      'create-cms-theme --defaults <directory> [--starter agency|journal|catalog] [--javascript] [--no-tailwind]'
    );
    console.table(starters);
    console.log(
      'Without arguments, start an interactive setup. --defaults creates files without installing dependencies.'
    );
    return;
  }
  const interactive = args.length === 0;
  const config = interactive ? await promptProject() : parseOptions(args);
  const dir = path.resolve(config.name);
  await createProject(dir, config);
  console.log(chalk.green('Created ' + config.starter + ' project at ' + dir));
  if (interactive && (await confirm({ message: 'Install dependencies now?', default: true }))) {
    // No user-controlled strings are interpolated into the command.
    const win = process.platform === 'win32';
    execFileSync(
      win ? 'cmd.exe' : 'pnpm',
      win
        ? ['/d', '/c', 'pnpm', 'install', '--ignore-workspace']
        : ['install', '--ignore-workspace'],
      { cwd: dir, stdio: 'inherit' }
    );
  } else {
    console.log('cd ' + config.name + '\npnpm install --ignore-workspace');
  }
  console.log(
    'Run pnpm dev inside the new directory. See README.md for live data and publication.'
  );
}

main(process.argv.slice(2)).catch((error: unknown) => {
  console.error(chalk.red(error instanceof Error ? error.message : String(error)));
  process.exitCode = 1;
});

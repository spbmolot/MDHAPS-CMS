#!/usr/bin/env node
/**
 * create-cms-plugin: scaffolds an MDHAPS plugin (Node.js) in ./<slug>.
 */

import path from 'path'

import { checkbox, confirm, input } from '@inquirer/prompts'
import chalk from 'chalk'
import fs from 'fs-extra'

import { AFTER_HOOKS, BEFORE_HOOKS, type Hook, renderPlugin, SLUG } from './template'

async function main() {
  console.log(chalk.bold.cyan('\n🔌 MDHAPS plugin\n'))

  const slug = await input({
    message: 'Slug (folder name, e.g. "reading-time"):',
    validate: (value) => SLUG.test(value) || 'Lower case letters, digits and "-"',
  })
  const target = path.resolve(process.cwd(), slug)
  if (await fs.pathExists(target)) {
    console.error(chalk.red(`\n${target} already exists`))
    process.exit(1)
  }

  const name = await input({ message: 'Name:', default: slug })
  const description = await input({ message: 'Description:', default: '' })
  const author = await input({ message: 'Author:', default: '' })
  const hooks = (await checkbox({
    message: 'Hooks:',
    choices: [
      ...BEFORE_HOOKS.map((hook) => ({ name: `${hook} (can change or refuse)`, value: hook })),
      ...AFTER_HOOKS.map((hook) => ({ name: `${hook} (after saving)`, value: hook })),
    ],
  })) as Hook[]
  const withRoute = await confirm({ message: 'Add an API route (/api/ext/<slug>/hello)?', default: true })
  const withSettings = await confirm({ message: 'Add a settings form?', default: false })

  const files = renderPlugin({ slug, name, description, author, hooks, withRoute, withSettings })
  await fs.ensureDir(target)
  for (const [file, content] of Object.entries(files)) {
    await fs.writeFile(path.join(target, file), content)
  }

  console.log(chalk.green(`\n✓ Plugin created in ${target}\n`))
  console.log('Next:')
  console.log(`  1. Copy ${slug}/ to plugins/ of your MDHAPS installation`)
  console.log('  2. Restart the plugin host (service mdhaps-plugins)')
  console.log('  3. Admin → Plugins → "Sync with server" → Enable\n')
}

main().catch((error) => {
  if (error?.name === 'ExitPromptError') process.exit(130)
  console.error(chalk.red(error instanceof Error ? error.message : String(error)))
  process.exit(1)
})

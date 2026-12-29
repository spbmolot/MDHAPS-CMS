/**
 * Files of a new MDHAPS plugin (Node.js, run by the plugin host).
 * Kept apart from the prompts so it can be tested.
 */

export const BEFORE_HOOKS = ['content.beforeSave', 'content.beforeDelete'] as const
export const AFTER_HOOKS = [
  'content.created',
  'content.updated',
  'content.published',
  'content.unpublished',
  'content.deleted',
  'media.uploaded',
  'media.deleted',
] as const
export type Hook = (typeof BEFORE_HOOKS)[number] | (typeof AFTER_HOOKS)[number]

export interface PluginOptions {
  slug: string
  name: string
  description: string
  author: string
  hooks: Hook[]
  withRoute: boolean
  withSettings: boolean
}

export const SLUG = /^[a-z0-9][a-z0-9-]{0,63}$/

const HOOK_BODIES: Record<Hook, string> = {
  'content.beforeSave': `    // Runs before a save (create, edit, publish). Return changed fields, or
    // ctx.reject('message') to refuse the save.
    'content.beforeSave'(content, ctx) {
      if (content.contentType !== 'post') return
      return { fields: { ...content.fields } }
    },`,
  'content.beforeDelete': `    // Runs before a delete; ctx.reject('message') keeps the content.
    'content.beforeDelete'(content, ctx) {
      ctx.log.info('deleting', { slug: content.slug })
    },`,
  'content.created': afterHook('content.created', 'content'),
  'content.updated': afterHook('content.updated', 'content'),
  'content.published': afterHook('content.published', 'content'),
  'content.unpublished': afterHook('content.unpublished', 'content'),
  'content.deleted': afterHook('content.deleted', 'content'),
  'media.uploaded': afterHook('media.uploaded', 'media'),
  'media.deleted': afterHook('media.deleted', 'media'),
}

function afterHook(hook: string, arg: string): string {
  return `    // After the change is saved; errors are only logged.
    async '${hook}'(${arg}, ctx) {
      ctx.log.info('${hook}', { id: ${arg}.id })
    },`
}

export function renderPlugin(options: PluginOptions): Record<string, string> {
  const { slug, name, description, author, hooks, withRoute, withSettings } = options
  if (!SLUG.test(slug)) throw new Error('slug: lower case letters, digits and "-"')

  const manifest: Record<string, unknown> = {
    slug,
    name,
    version: '0.1.0',
    description,
    author,
    main: 'index.js',
    requires: {
      cms: '>=1.8.0 <2.0.0',
      api: '>=1.8.0 <2.0.0',
      pluginApi: '>=1.2.0 <2.0.0',
      capabilities: [
        ...(hooks.length ? ['hooks'] : []),
        ...(withRoute ? ['routes'] : []),
        ...(withSettings ? ['settings'] : []),
      ],
    },
  }
  if (withSettings) {
    manifest.settings = {
      type: 'object',
      properties: {
        greeting: { type: 'string', title: 'Greeting', default: 'Hello' },
      },
    }
  }

  const hookCode = hooks.map((hook) => HOOK_BODIES[hook]).join('\n\n')
  const routeCode = withRoute
    ? `
  routes: [
    // GET /api/ext/${slug}/hello — auth: public | user | editor | admin
    {
      method: 'GET',
      path: '/hello',
      auth: 'public',
      handler(req, ctx) {
        return { body: { message: \`\${${withSettings ? 'ctx.settings.greeting' : "'Hello'"}} from ${slug}\`, user: ctx.user } }
      },
    },
  ],`
    : ''

  const indexJs = `// @ts-check
// ${name}: an MDHAPS plugin. Contract and types: packages/plugin-api, guide: docs/en/plugins.md

/** @type {import('@mdhaps/plugin-api').PluginDefinition${withSettings ? '<{ greeting: string }>' : ''}} */
module.exports = {
  hooks: {
${hookCode}
  },${routeCode}
}
`

  const readme = `# ${name}

${description}

## Установка

1. Скопировать папку \`${slug}\` в \`plugins/\` установки MDHAPS.
2. Перезапустить сервис \`mdhaps-plugins\`.
3. Админка → Plugins → «Sync with server» → Enable.
${withRoute ? `\nМаршрут: \`GET /api/ext/${slug}/hello\`.\n` : ''}`

  const packageJson = {
    name: `mdhaps-plugin-${slug}`,
    version: '0.1.0',
    private: true,
    description,
    main: 'index.js',
    requires: {
      cms: '>=1.8.0 <2.0.0',
      api: '>=1.8.0 <2.0.0',
      pluginApi: '>=1.2.0 <2.0.0',
      capabilities: [
        ...(hooks.length ? ['hooks'] : []),
        ...(withRoute ? ['routes'] : []),
        ...(withSettings ? ['settings'] : []),
      ],
    },
    license: 'MIT',
  }

  return {
    'plugin.json': JSON.stringify(manifest, null, 2) + '\n',
    'index.js': indexJs,
    'package.json': JSON.stringify(packageJson, null, 2) + '\n',
    'README.md': readme,
  }
}

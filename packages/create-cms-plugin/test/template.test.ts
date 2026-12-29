import { mkdtempSync, writeFileSync } from 'fs'
import { createRequire } from 'module'
import { tmpdir } from 'os'
import path from 'path'

import { describe, expect, it } from 'vitest'

import { AFTER_HOOKS, BEFORE_HOOKS, renderPlugin } from '../src/template'

const require = createRequire(import.meta.url)

function generate(options: Partial<Parameters<typeof renderPlugin>[0]> = {}) {
  const files = renderPlugin({
    slug: 'reading-time',
    name: 'Reading time',
    description: 'Test',
    author: 'Me',
    hooks: [...BEFORE_HOOKS, ...AFTER_HOOKS],
    withRoute: true,
    withSettings: true,
    ...options,
  })
  const dir = path.join(mkdtempSync(path.join(tmpdir(), 'plugin-')), 'reading-time')
  require('fs').mkdirSync(dir)
  for (const [file, content] of Object.entries(files)) writeFileSync(path.join(dir, file), content)
  return { dir, files }
}

describe('renderPlugin', () => {
  it('writes a manifest and a module the plugin host can load', async () => {
    const { dir, files } = generate()
    const manifest = JSON.parse(files['plugin.json'])
    expect(manifest).toMatchObject({ slug: 'reading-time', name: 'Reading time', main: 'index.js' })
    expect(manifest.requires).toEqual({
      cms: '>=1.8.0 <2.1.0',
      api: '>=1.8.0 <2.1.0',
      pluginApi: '>=1.2.0 <2.0.0',
      capabilities: ['hooks', 'routes', 'settings'],
    })
    expect(JSON.parse(files['package.json']).requires).toEqual(manifest.requires)
    expect(manifest.settings.properties.greeting.default).toBe('Hello')

    const plugin = require(path.join(dir, 'index.js'))
    expect(Object.keys(plugin.hooks)).toEqual([...BEFORE_HOOKS, ...AFTER_HOOKS])

    const draft = { contentType: 'post', fields: { title: 'x' } }
    expect(plugin.hooks['content.beforeSave'](draft, {})).toEqual({ fields: { title: 'x' } })

    const [route] = plugin.routes
    expect(route).toMatchObject({ method: 'GET', path: '/hello', auth: 'public' })
    const response = route.handler({}, { settings: { greeting: 'Hi' }, user: null })
    expect(response.body.message).toBe('Hi from reading-time')
  })

  it('leaves out what was not asked for', () => {
    const { dir, files } = generate({ hooks: [], withRoute: false, withSettings: false })
    expect(JSON.parse(files['plugin.json']).requires.capabilities).toEqual([])
    expect(JSON.parse(files['plugin.json']).settings).toBeUndefined()
    const plugin = require(path.join(dir, 'index.js'))
    expect(plugin.hooks).toEqual({})
    expect(plugin.routes).toBeUndefined()
  })

  it('refuses a bad slug', () => {
    expect(() => generate({ slug: 'Bad Slug' })).toThrow(/slug/)
  })
})

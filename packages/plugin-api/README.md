# @mdhaps/plugin-api

Контракт плагинов MDHAPS: типы TypeScript для `plugin.json`, хуков, маршрутов и `ctx`,
а также функция `definePlugin` (она только помогает с типами).

Плагины — это модули Node.js; их выполняет сервис `core/plugin-host`.
Руководство: [`docs/ru/plugins.md`](../../docs/ru/plugins.md). Пример: [`examples/plugins/seo`](../../examples/plugins/seo).

```js
// @ts-check
/** @type {import('@mdhaps/plugin-api').PluginDefinition} */
module.exports = {
  hooks: {
    'content.beforeSave'(content, ctx) {
      if (!content.fields.title) ctx.reject('Title is required')
    },
  },
}
```

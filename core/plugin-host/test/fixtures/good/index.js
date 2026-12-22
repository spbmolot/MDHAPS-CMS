module.exports = {
  hooks: {
    'content.beforeSave'(content, ctx) {
      if (content.fields.title === 'forbidden') ctx.reject('Title "forbidden" is not allowed');
      if (content.fields.title === 'crash') throw new Error('boom');
      return {
        fields: { ...content.fields, title: `${ctx.settings.prefix} ${content.fields.title}` },
        slug: 'ignored',
      };
    },
    'content.beforeDelete'(content, ctx) {
      if (content.fields.locked) ctx.reject('locked');
    },
    'content.published'() {
      throw new Error('after-hook failure');
    },
  },
  routes: [
    {
      method: 'GET',
      path: '/hello/:name',
      auth: 'public',
      handler: (req, ctx) => ({ body: { hello: req.params.name, user: ctx.user, q: req.query } }),
    },
    {
      method: 'POST',
      path: '/echo',
      auth: 'user',
      handler: (req) => ({ status: 201, headers: { 'X-Test': 'yes' }, body: req.body }),
    },
    {
      method: 'GET',
      path: '/text',
      auth: 'public',
      handler: () => ({ headers: { 'Content-Type': 'application/xml' }, body: '<ok/>' }),
    },
    {
      method: 'GET',
      path: '/broken',
      auth: 'public',
      handler: () => {
        throw new Error('secret internals');
      },
    },
    {
      method: 'POST',
      path: '/translate',
      auth: 'editor',
      handler: (req) => ({ body: { fields: req.body?.fields ?? {} } }),
    },
  ],
};

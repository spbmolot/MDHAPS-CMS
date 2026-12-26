module.exports = {
  routes: [
    {
      method: 'POST',
      path: '/stamp',
      auth: 'editor',
      async handler(req) {
        const { width, height, text } = req.body ?? {};
        if (
          ![width, height].every((n) => Number.isInteger(n) && n >= 64) ||
          width * height > 24000000 ||
          typeof text !== 'string' ||
          text.length > 64 ||
          !/[\p{L}\p{N}\p{S}]/u.test(text)
        )
          return { status: 400, body: { detail: 'Invalid photo dimensions or signature' } };

        const fontSize = Math.max(12, Math.round(Math.min(width, height) / 20));
        return {
          body: {
            signature: text.trim(),
            fontSize,
            padding: Math.ceil(fontSize / 2),
          },
        };
      },
    },
  ],
};

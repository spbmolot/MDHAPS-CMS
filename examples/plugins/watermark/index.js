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
          /[\p{Cc}\p{Bidi_Control}]/u.test(text) ||
          !/[\p{L}\p{N}\p{S}]/u.test(text)
        )
          return { status: 400, body: { detail: 'Invalid photo dimensions or signature' } };

        // Plan in output pixels so WebP scaling never erases the watermark.
        const scale = Math.min(1, 16383 / Math.max(width, height));
        const side = Math.round(Math.min(width, height) * scale);
        if (side < 36) return { status: 400, body: { detail: 'Photo too narrow for watermark' } };
        const fontSize = Math.max(12, Math.round(side / 20));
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

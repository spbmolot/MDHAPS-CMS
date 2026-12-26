// Plan the crops in upright image coordinates. No original bytes leave the CMS.
function plan({ width, height, focus } = {}) {
  if (![width, height].every((n) => Number.isInteger(n) && n > 0) || width * height > 24000000)
    return null;
  const { x, y } = focus ?? { x: 0.5, y: 0.5 };
  if (![x, y].every((n) => Number.isFinite(n) && n >= 0 && n <= 1)) return null;

  function frame(w, h, limit) {
    const scale = Math.min(1, limit / Math.max(w, h));
    return {
      left: (width - w) * x,
      top: (height - h) * y,
      w,
      h,
      width: Math.max(1, Math.round(w * scale)),
      height: Math.max(1, Math.round(h * scale)),
    };
  }
  const side = Math.min(width, height);
  return [
    frame(Math.min(width, (height * 16) / 9), Math.min(height, (width * 9) / 16), 1600),
    frame(side, side, 320),
    frame(width, height, 4096),
  ];
}

module.exports = {
  routes: [
    {
      method: 'POST',
      path: '/copies',
      auth: 'editor',
      async handler(req) {
        const frames = plan(req.body ?? {});
        return frames
          ? { body: { frames } }
          : { status: 400, body: { detail: 'Invalid photo dimensions or focus' } };
      },
    },
  ],
};

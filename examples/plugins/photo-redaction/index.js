function validPlan({ width, height, areas }) {
  return (
    [width, height].every((n) => Number.isInteger(n) && n > 0) &&
    width * height <= 24000000 &&
    Array.isArray(areas) &&
    areas.length > 0 &&
    areas.every((area) => {
      if (!area) return false;
      const { left, top, right, bottom } = area;
      return (
        [left, top, right, bottom].every(Number.isInteger) &&
        0 <= left &&
        left < right &&
        right <= width &&
        0 <= top &&
        top < bottom &&
        bottom <= height
      );
    })
  );
}

module.exports = {
  routes: [
    {
      method: 'POST',
      path: '/redact',
      auth: 'editor',
      async handler(req) {
        if (!validPlan(req.body ?? {}))
          return { status: 400, body: { detail: 'Invalid photo dimensions or redaction areas' } };
        return { body: { approved: req.body.areas.length, fill: '#000000' } };
      },
    },
  ],
};

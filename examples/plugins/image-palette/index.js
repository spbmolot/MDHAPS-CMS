module.exports = {
  routes: [
    {
      method: 'POST',
      path: '/palette',
      auth: 'editor',
      async handler(req) {
        const counts = req.body?.counts;
        const valid =
          Array.isArray(counts) &&
          counts.length > 0 &&
          counts.length <= 4096 &&
          counts.every(
            (entry) =>
              Array.isArray(entry) &&
              entry.length === 2 &&
              Number.isInteger(entry[0]) &&
              entry[0] >= 0 &&
              entry[0] <= 0xffffff &&
              Number.isSafeInteger(entry[1]) &&
              entry[1] > 0
          );
        if (!valid || new Set(counts.map(([rgb]) => rgb)).size !== counts.length)
          return { status: 400, body: { detail: 'Expected a non-empty RGB histogram' } };

        const colors = counts
          .sort((a, b) => b[1] - a[1])
          .slice(0, 2)
          .map(([rgb]) => '#' + rgb.toString(16).padStart(6, '0').toUpperCase());
        return { body: { colors } };
      },
    },
  ],
};

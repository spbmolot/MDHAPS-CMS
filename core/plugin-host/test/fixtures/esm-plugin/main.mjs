export default {
  hooks: {
    'content.beforeSave': async (content) => ({ fields: { ...content.fields, esm: true } }),
  },
};

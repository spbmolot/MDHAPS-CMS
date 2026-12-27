module.exports = {
  hooks: { 'content.beforeSave': () => new Promise((resolve) => setTimeout(resolve, 5000)) },
};

/* eslint-env browser */
(() => {
  const search = document.querySelector('#q');
  const links = Array.from(document.querySelectorAll('#topics a'));
  const empty = document.querySelector('#empty');
  function filter() {
    const terms = search.value.trim().toLowerCase().split(/\s+/);
    for (const link of links) {
      const body = window.manualIndex[link.dataset.page];
      link.hidden = !terms.every((term) => body.includes(term));
    }
    empty.hidden = links.some((link) => !link.hidden);
  }
  search.addEventListener('input', filter);
  search.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.isComposing) links.find((link) => !link.hidden)?.click();
  });
  filter();
  search.disabled = false;
})();

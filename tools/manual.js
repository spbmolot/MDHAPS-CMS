/* eslint-env browser */
(() => {
  const search = document.querySelector('#q');
  const links = Array.from(document.querySelectorAll('#topics a'));
  const empty = document.querySelector('#empty');
  const menu = document.querySelector('header details');
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && menu.open) {
      menu.open = false;
      menu.querySelector('summary').focus();
    }
  });
  document.addEventListener('click', (event) => {
    if (menu.open && !menu.contains(event.target)) menu.open = false;
  });
  // Match compatibility forms (such as full-width API names) and optional
  // Arabic vowel marks without dropping meaningful marks in Devanagari.
  function normalize(text) {
    return text
      .normalize('NFKC')
      .toLowerCase()
      .replace(/\u0640|[\u064b-\u0652]|\u0670/gu, '')
      .replace(/[آأإٱ]/g, 'ا')
      .replace(/\p{Script=Latin}+/gu, (word) => word.normalize('NFD').replace(/\p{M}/gu, ''));
  }
  const index = links.map((link) => [link, normalize(window.manualIndex[link.dataset.page])]);
  function filter() {
    const terms = normalize(search.value.trim()).split(/\s+/);
    for (const [link, body] of index) {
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

/* eslint-disable @typescript-eslint/no-var-requires */
// Compiles trusted repository Markdown. No runtime network, CDN or server dependency.
const fs = require('node:fs');
const path = require('node:path');

const md = require('markdown-it')({ html: false });

const { locales, pages, published, navigation } = require('../docs/manual.json');
const version = require('../package.json').version;
const out = path.resolve(__dirname, '../dist/docs');
const read = (file) =>
  fs.readFileSync(path.resolve(__dirname, '..', file), 'utf8').replace(/\r\n/g, '\n');
const esc = md.utils.escapeHtml;
const fileFor = (name) => (name === 'README' ? 'index' : name) + '.html';
const write = (filename, data) => {
  const file = path.join(out, filename);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, data);
};
const header = (lang, title, prefix) => `<!doctype html>
<html lang="${lang}" dir="${locales[lang][1]}">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>${esc(title)} · MDHAPS</title>
<link rel="stylesheet" href="${prefix}manual.css"></head><body>`;
const links = (slug, current) =>
  published
    .map((lang) => {
      const [name, dir] = locales[lang];
      const file = (current ? '../' : '') + lang + '/' + fileFor(slug);
      const active = lang === current ? ' aria-current="page"' : '';
      const label = current
        ? ''
        : `<small>${esc(
            read('docs/' + lang + '/README.md')
              .split('\n')[0]
              .slice(2)
          )}</small>`;
      return `<a lang="${lang}" dir="${dir}" hreflang="${lang}" href="${file}"${active}>${esc(name)}${label}</a>`;
    })
    .join('');
const repo = 'https://github.com/spbmolot/MDHAPS-CMS/blob/master/';
md.renderer.rules.link_open = (tokens, i, options, env, self) => {
  const link = tokens[i].attrGet('href');
  if (!link.includes(':') && !link.startsWith('#')) {
    const [target, hash] = link.split('#');
    const location = path.posix.normalize(path.posix.join('docs', env.lang, target));
    const local = location.match(/^docs\/([a-z]{2})\/([a-z-]+|README)\.md$/);
    let dest = repo + location;
    if (local && published.includes(local[1]) && pages.includes(local[2])) {
      dest = '../' + local[1] + '/' + fileFor(local[2]);
    } else if (
      ['LICENSE', 'THIRD_PARTY_NOTICES.md'].includes(location) ||
      location.startsWith('licenses/')
    ) {
      dest = '../' + location;
    }
    tokens[i].attrSet('href', dest + (hash ? '#' + hash : ''));
  }
  return self.renderToken(tokens, i, options);
};
md.renderer.rules.heading_open = (tokens, i, options, env, self) => {
  const text = tokens[i + 1].content
    .toLowerCase()
    .replace(/[^\p{L}\p{M}\p{N}_ -]/gu, '')
    .replace(/ /g, '-');
  tokens[i].attrSet('id', text);
  return self.renderToken(tokens, i, options);
};
write('LICENSE', read('LICENSE'));
write(
  'THIRD_PARTY_NOTICES.md',
  read('THIRD_PARTY_NOTICES.md').replace(/docs\/(en|ru)\/licensing\.md/g, '$1/licensing.html')
);
for (const file of fs.readdirSync(path.resolve(__dirname, '../licenses'))) {
  if (file.endsWith('.txt')) write('licenses/' + file, read('licenses/' + file));
}
for (const ext of ['css', 'js']) write('manual.' + ext, read('tools/manual.' + ext));
write(
  'index.html',
  header('en', 'Documentation', '') +
    `<main class="landing">
<h1>MDHAPS <small>v${esc(version)}</small></h1>
<nav>${links('README')}</nav></main></body></html>`
);
for (const lang of published) {
  const [search, example, noResults, prev, next, notices] = navigation[lang].map(esc);
  const items = pages.map((slug) => {
    const body = read('docs/' + lang + '/' + slug + '.md');
    return { slug, body, title: body.split('\n')[0].slice(2).trim() };
  });
  const order = items
    .map(({ slug, title }) => `<a data-page="${slug}" href="${fileFor(slug)}">${esc(title)}</a>`)
    .join('');
  const index = Object.fromEntries(items.map(({ slug, body }) => [slug, body]));
  write(lang + '/search.js', 'window.manualIndex = ' + JSON.stringify(index) + ';');
  for (const [n, { slug, title, body }] of items.entries()) {
    const chapter = (step, label) =>
      items[n + step]
        ? `<a href="${fileFor(items[n + step].slug)}"><small>${label}</small>${esc(items[n + step].title)}</a>`
        : '<span></span>';
    write(
      lang + '/' + fileFor(slug),
      header(lang, title, '../') +
        `
<header>
<a class="brand" dir="ltr" href="index.html">MDHAPS <small>v${esc(version)}</small></a>
<details><summary>${esc(locales[lang][0])}</summary><nav>${links(slug, lang)}</nav></details>
</header>
<div class="grid"><aside><label for="q">${search}</label>
<input type="search" id="q" dir="auto" placeholder="${example}" autocomplete="off" disabled>
<nav id="topics">${order.replace('data-page="' + slug + '"', 'aria-current="page" data-page="' + slug + '"')}</nav>
<p hidden id="empty" role="status">${noResults}</p></aside>
<main><span class="count" dir="ltr">${String(n + 1).padStart(2, '0')} / ${items.length}</span>
${md.render(body, { lang })}
<footer>${chapter(-1, prev)}${chapter(1, next)}</footer>
<p><a href="../LICENSE">MIT</a> · <a href="../THIRD_PARTY_NOTICES.md">${notices}</a></p></main></div>
<script src="search.js"></script><script src="../manual.js"></script></body></html>`
    );
  }
}
console.log('Offline manual in dist/docs/index.html');

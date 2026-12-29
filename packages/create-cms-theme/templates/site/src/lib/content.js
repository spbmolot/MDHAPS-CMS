import { cache } from 'react';
import { notFound } from 'next/navigation';
import starter from '../../starter.json';

export const project = String('__STARTER__');
export const { brand, locales } = starter;
export const prefix = { agency: 'services', journal: 'articles', catalog: 'products' }[project];
export const formSlug = starter.form.slug;
const size = 12;

// Keep the base URL server-side. Never fall back to bundled samples on a live site.
export function apiBase() {
  const url = process.env.MDHAPS_API_URL || process.env.NEXT_PUBLIC_API_URL;
  if (!url) return null;
  const root = url.replace(/\/+$/, '');
  return root.endsWith('/api') ? root : root + '/api';
}

const siteLanguages = cache(async () => {
  if (!apiBase()) return { primary: locales[0], active: locales };
  const rows = await read('/i18n/locales', { active_only: true });
  const supported = (rows || []).filter((row) => row.is_active && locales.includes(row.code));
  const active = locales.filter((code) => supported.some((row) => row.code === code));
  const primary = supported.find((row) => row.is_default)?.code || active[0];
  return { primary, active };
});

export async function language(path = []) {
  const { primary, active } = await siteLanguages();
  return active.includes(path[0]) ? path[0] : primary || locales[0];
}

export function link(locale, ...segments) {
  return '/' + [locale, ...segments].map(encodeURIComponent).join('/');
}

async function read(path, params) {
  const response = await fetch(apiBase() + path + '?' + new URLSearchParams(params), {
    cache: 'no-store',
    redirect: 'error',
    credentials: 'omit',
    signal: AbortSignal.timeout(8000),
  });
  if (response.status === 404) return null;
  if (!response.ok) throw new Error('Content API returned HTTP ' + response.status);
  return response.json();
}

const record = cache(async (kind, slug, locale, token) => {
  if (!apiBase()) {
    if (token) return null;
    const data = kind === starter.homeType ? starter.pages : starter.items;
    const sample = data.find((item) => item.slug === slug);
    return sample
      ? {
          ...sample[locales[0]],
          ...sample[locale],
          slug,
          published: locales.filter((code) => sample[code]?.title),
        }
      : null;
  }
  const key = encodeURIComponent(kind) + '/' + encodeURIComponent(slug);
  const entry = await read(
    '/content/' + key,
    token ? { draft_token: token, require_preview: 'true' } : {}
  );
  if (!entry) return null;
  const translation =
    !token && entry.published_locales && !entry.published_locales.includes(locale)
      ? null
      : await read(
          '/i18n/content/' + key + '/translations/' + encodeURIComponent(locale),
          token ? { draft_token: token } : {}
        );
  // Match the list endpoint: an untranslated field keeps its source value.
  const overlay = (fields) =>
    Object.fromEntries(
      Object.entries(fields ?? {}).filter(
        ([, value]) => value != null && value !== '' && (!Array.isArray(value) || value.length > 0)
      )
    );
  return {
    ...entry.fields,
    ...overlay(translation?.fields),
    slug,
    published: (entry.published_locales ?? []).filter((code) => code !== locale || translation),
    meta: { ...entry.meta, ...overlay(translation?.meta) },
  };
});

const collection = cache(async (locale, page) => {
  if (!apiBase()) {
    return {
      items: starter.items.slice((page - 1) * size, page * size).map((item) => ({
        ...item[locales[0]],
        ...item[locale],
        slug: item.slug,
      })),
      pages: Math.ceil(starter.items.length / size),
    };
  }
  const result = await read('/content/' + starter.type, {
    locale,
    page,
    limit: size,
    status: 'published',
  });
  if (!result) return { items: [], pages: 0 };
  return {
    items: result.items.map((item) => ({ ...item.fields, slug: item.slug })),
    pages: result.pages,
  };
});

export async function resolvePage(path = [], query = {}) {
  const { primary, active } = await siteLanguages();
  if (!primary || (locales.includes(path[0]) && !active.includes(path[0]))) notFound();
  const locale = await language(path);
  const route = path[0] === locale ? path.slice(1) : path;
  const list = route[0] === prefix && route.length === 1;
  const detail = route[0] === prefix && route.length === 2;
  const slug = detail ? route[1] : route[0] || 'home';
  if (
    (route.length > 1 && !detail) ||
    !slug ||
    slug.length > 255 ||
    /[\\/\u0000]/.test(slug) ||
    /^\.{1,2}$/.test(slug)
  )
    notFound();
  const token = query.preview_token;
  if (token !== undefined && (list || typeof token !== 'string' || !token || token.length > 8192))
    notFound();
  const page = Number(list ? (query.page ?? 1) : 1);
  if (!Number.isSafeInteger(page) || page < 1 || page > 1000000) notFound();

  const item = list
    ? null
    : await record(detail ? starter.type : starter.homeType, slug, locale, token);
  if (!list && !item) notFound();
  const menus = await Promise.all(
    ['home', 'about', 'contact'].map((key) => record(starter.homeType, key, locale, undefined))
  );
  const records = list || (!detail && slug === 'home') ? await collection(locale, page) : null;
  if (page > 1 && page > records.pages) notFound();
  const tail = !detail && slug === 'home' ? [] : route;
  const suffix = page > 1 ? '?page=' + page : '';
  const paths = Object.fromEntries(active.map((code) => [code, link(code, ...tail) + suffix]));
  // A fallback may be read in another language, but is not another translation.
  const published = (list ? menus[0] : item)?.published ?? [];
  const live = active.filter((code) => code === primary || published.includes(code));
  const alternates =
    live.includes(locale) && !token
      ? {
          canonical: paths[locale],
          languages: Object.fromEntries([
            ...live.map((code) => [code, paths[code]]),
            ['x-default', paths[primary]],
          ]),
        }
      : { canonical: paths[primary] };
  const title = list ? menus[0]?.listLabel || prefix : item.title;
  const description = list ? menus[0]?.description : item.description;
  return {
    locale,
    list,
    detail,
    slug,
    token,
    page,
    item,
    menus,
    records,
    paths,
    alternates,
    title,
    description,
  };
}

export async function formDefinition(locale) {
  if (!apiBase()) return null;
  try {
    const form = await read('/public/forms/' + encodeURIComponent(formSlug), { locale });
    if (
      !form ||
      !form.fields.every(
        (f) =>
          ['text', 'textarea', 'email', 'tel'].includes(f.type) &&
          !f.condition &&
          !['website', 'consent'].includes(f.key)
      )
    )
      return null;
    return form;
  } catch {
    // Keep editorial content readable during an interruption of the forms service.
    return null;
  }
}
